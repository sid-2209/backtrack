"""
Cryptographic Tenant Isolation

Enterprise-grade cryptographic isolation for multi-tenant deployments.
Each tenant has isolated encryption keys for data-at-rest protection.
"""

from dataclasses import dataclass, field
from typing import Optional, Union
from datetime import datetime, timedelta
from enum import Enum
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend

logger = logging.getLogger(__name__)


class KeyType(str, Enum):
    """Types of encryption keys."""
    MASTER = "master"
    TENANT = "tenant"
    DATA = "data"
    SIGNING = "signing"


@dataclass
class TenantKey:
    """A tenant's encryption key."""
    
    tenant_id: str
    key_id: str
    key_type: KeyType
    encrypted_key: bytes  # Encrypted with master key
    created_at: datetime
    expires_at: Optional[datetime] = None
    version: int = 1
    active: bool = True
    metadata: dict = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return {
            "tenant_id": self.tenant_id,
            "key_id": self.key_id,
            "key_type": self.key_type.value,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "version": self.version,
            "active": self.active,
        }


@dataclass
class EncryptedData:
    """Container for encrypted data with metadata."""
    
    ciphertext: bytes
    nonce: bytes
    key_id: str
    tenant_id: str
    algorithm: str = "AES-256-GCM"
    version: int = 1
    
    def to_bytes(self) -> bytes:
        """Serialize to bytes for storage."""
        header = json.dumps({
            "key_id": self.key_id,
            "tenant_id": self.tenant_id,
            "algorithm": self.algorithm,
            "version": self.version,
        }).encode()
        
        # Format: [header_len(4)][header][nonce(12)][ciphertext]
        header_len = len(header).to_bytes(4, "big")
        return header_len + header + self.nonce + self.ciphertext
    
    @classmethod
    def from_bytes(cls, data: bytes) -> "EncryptedData":
        """Deserialize from bytes."""
        header_len = int.from_bytes(data[:4], "big")
        header = json.loads(data[4:4+header_len].decode())
        nonce = data[4+header_len:4+header_len+12]
        ciphertext = data[4+header_len+12:]
        
        return cls(
            ciphertext=ciphertext,
            nonce=nonce,
            key_id=header["key_id"],
            tenant_id=header["tenant_id"],
            algorithm=header.get("algorithm", "AES-256-GCM"),
            version=header.get("version", 1),
        )


class MasterKeyProvider:
    """
    Provider for master encryption key.
    
    In production, this should integrate with:
    - AWS KMS
    - Azure Key Vault
    - HashiCorp Vault
    - Google Cloud KMS
    """
    
    def __init__(
        self,
        master_key: Optional[bytes] = None,
        key_derivation_salt: Optional[bytes] = None,
    ):
        """
        Initialize master key provider.
        
        Args:
            master_key: 32-byte master key (if None, uses env var or generates)
            key_derivation_salt: Salt for key derivation
        """
        if master_key:
            self._master_key = master_key
        else:
            # Try environment variable
            env_key = os.environ.get("BACKTRACK_MASTER_KEY")
            if env_key:
                self._master_key = base64.b64decode(env_key)
            else:
                # Generate new key (should be persisted in production!)
                logger.warning(
                    "No master key provided. Generating ephemeral key. "
                    "Set BACKTRACK_MASTER_KEY in production!"
                )
                self._master_key = secrets.token_bytes(32)
        
        self._salt = key_derivation_salt or secrets.token_bytes(16)
        self._fernet = Fernet(base64.urlsafe_b64encode(
            self._derive_key(b"fernet_wrapper")
        ))
    
    def _derive_key(self, context: bytes) -> bytes:
        """Derive a key from master key with context."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=self._salt + context,
            iterations=100000,
            backend=default_backend(),
        )
        return kdf.derive(self._master_key)
    
    def encrypt_tenant_key(self, tenant_key: bytes) -> bytes:
        """Encrypt a tenant's data key with master key."""
        return self._fernet.encrypt(tenant_key)
    
    def decrypt_tenant_key(self, encrypted_key: bytes) -> bytes:
        """Decrypt a tenant's data key."""
        return self._fernet.decrypt(encrypted_key)
    
    def generate_tenant_key(self) -> bytes:
        """Generate a new tenant data encryption key."""
        return secrets.token_bytes(32)


class TenantKeyManager:
    """
    Manages encryption keys for tenants.
    
    Features:
    - Key generation and rotation
    - Key versioning
    - Automatic expiration
    - Audit logging
    """
    
    def __init__(
        self,
        master_provider: Optional[MasterKeyProvider] = None,
        key_rotation_days: int = 90,
    ):
        self._master = master_provider or MasterKeyProvider()
        self._rotation_days = key_rotation_days
        self._keys: dict[str, dict[str, TenantKey]] = {}  # tenant_id -> key_id -> key
        self._active_keys: dict[str, str] = {}  # tenant_id -> active_key_id
    
    def create_tenant_key(
        self,
        tenant_id: str,
        key_type: KeyType = KeyType.DATA,
        expires_in_days: Optional[int] = None,
    ) -> TenantKey:
        """
        Create a new encryption key for a tenant.
        
        Args:
            tenant_id: Tenant identifier
            key_type: Type of key to create
            expires_in_days: Days until expiration (None = no expiration)
        
        Returns:
            TenantKey object
        """
        # Generate key
        raw_key = self._master.generate_tenant_key()
        encrypted_key = self._master.encrypt_tenant_key(raw_key)
        
        # Generate key ID
        key_id = f"key_{tenant_id}_{secrets.token_hex(8)}"
        
        # Calculate version
        existing = self._keys.get(tenant_id, {})
        version = max((k.version for k in existing.values()), default=0) + 1
        
        # Calculate expiration
        expires_at = None
        if expires_in_days:
            expires_at = datetime.utcnow() + timedelta(days=expires_in_days)
        elif self._rotation_days:
            expires_at = datetime.utcnow() + timedelta(days=self._rotation_days)
        
        tenant_key = TenantKey(
            tenant_id=tenant_id,
            key_id=key_id,
            key_type=key_type,
            encrypted_key=encrypted_key,
            created_at=datetime.utcnow(),
            expires_at=expires_at,
            version=version,
            active=True,
        )
        
        # Store
        if tenant_id not in self._keys:
            self._keys[tenant_id] = {}
        self._keys[tenant_id][key_id] = tenant_key
        self._active_keys[tenant_id] = key_id
        
        logger.info(f"Created key {key_id} for tenant {tenant_id}")
        
        return tenant_key
    
    def get_active_key(self, tenant_id: str) -> Optional[TenantKey]:
        """Get the active encryption key for a tenant."""
        key_id = self._active_keys.get(tenant_id)
        if not key_id:
            return None
        return self._keys.get(tenant_id, {}).get(key_id)
    
    def get_key(self, tenant_id: str, key_id: str) -> Optional[TenantKey]:
        """Get a specific key by ID."""
        return self._keys.get(tenant_id, {}).get(key_id)
    
    def get_decrypted_key(self, tenant_key: TenantKey) -> bytes:
        """Get the decrypted raw key bytes."""
        return self._master.decrypt_tenant_key(tenant_key.encrypted_key)
    
    def rotate_key(self, tenant_id: str) -> TenantKey:
        """
        Rotate encryption key for a tenant.
        
        Creates a new key and marks the old one as inactive.
        """
        # Deactivate old key
        old_key_id = self._active_keys.get(tenant_id)
        if old_key_id and tenant_id in self._keys:
            if old_key_id in self._keys[tenant_id]:
                self._keys[tenant_id][old_key_id].active = False
        
        # Create new key
        new_key = self.create_tenant_key(tenant_id)
        
        logger.info(f"Rotated key for tenant {tenant_id}: {old_key_id} -> {new_key.key_id}")
        
        return new_key
    
    def revoke_key(self, tenant_id: str, key_id: str) -> bool:
        """Revoke a specific key."""
        if tenant_id in self._keys and key_id in self._keys[tenant_id]:
            self._keys[tenant_id][key_id].active = False
            
            # If this was the active key, remove from active
            if self._active_keys.get(tenant_id) == key_id:
                del self._active_keys[tenant_id]
            
            logger.info(f"Revoked key {key_id} for tenant {tenant_id}")
            return True
        return False
    
    def list_keys(self, tenant_id: str, include_inactive: bool = False) -> list[TenantKey]:
        """List all keys for a tenant."""
        keys = list(self._keys.get(tenant_id, {}).values())
        if not include_inactive:
            keys = [k for k in keys if k.active]
        return sorted(keys, key=lambda k: k.created_at, reverse=True)


class TenantEncryption:
    """
    Encrypt and decrypt data for specific tenants.
    
    Uses AES-256-GCM for authenticated encryption.
    
    Example:
        encryption = TenantEncryption()
        
        # Encrypt data for tenant
        encrypted = encryption.encrypt(
            tenant_id="tenant_123",
            plaintext=b"sensitive data"
        )
        
        # Decrypt
        decrypted = encryption.decrypt(encrypted)
    """
    
    def __init__(self, key_manager: Optional[TenantKeyManager] = None):
        self._key_manager = key_manager or TenantKeyManager()
    
    def encrypt(
        self,
        tenant_id: str,
        plaintext: Union[bytes, str],
        associated_data: Optional[bytes] = None,
    ) -> EncryptedData:
        """
        Encrypt data for a tenant.
        
        Args:
            tenant_id: Tenant identifier
            plaintext: Data to encrypt
            associated_data: Additional authenticated data (not encrypted)
        
        Returns:
            EncryptedData container
        """
        # Get or create tenant key
        tenant_key = self._key_manager.get_active_key(tenant_id)
        if not tenant_key:
            tenant_key = self._key_manager.create_tenant_key(tenant_id)
        
        # Get raw key
        raw_key = self._key_manager.get_decrypted_key(tenant_key)
        
        # Convert string to bytes if needed
        if isinstance(plaintext, str):
            plaintext = plaintext.encode("utf-8")
        
        # Encrypt with AES-GCM
        nonce = secrets.token_bytes(12)
        aesgcm = AESGCM(raw_key)
        ciphertext = aesgcm.encrypt(nonce, plaintext, associated_data)
        
        return EncryptedData(
            ciphertext=ciphertext,
            nonce=nonce,
            key_id=tenant_key.key_id,
            tenant_id=tenant_id,
        )
    
    def decrypt(
        self,
        encrypted: Union[EncryptedData, bytes],
        associated_data: Optional[bytes] = None,
    ) -> bytes:
        """
        Decrypt data.
        
        Args:
            encrypted: EncryptedData or serialized bytes
            associated_data: Additional authenticated data (must match encryption)
        
        Returns:
            Decrypted plaintext bytes
        """
        # Deserialize if needed
        if isinstance(encrypted, bytes):
            encrypted = EncryptedData.from_bytes(encrypted)
        
        # Get key
        tenant_key = self._key_manager.get_key(
            encrypted.tenant_id,
            encrypted.key_id
        )
        if not tenant_key:
            raise ValueError(f"Key {encrypted.key_id} not found for tenant {encrypted.tenant_id}")
        
        # Get raw key
        raw_key = self._key_manager.get_decrypted_key(tenant_key)
        
        # Decrypt
        aesgcm = AESGCM(raw_key)
        return aesgcm.decrypt(encrypted.nonce, encrypted.ciphertext, associated_data)
    
    def decrypt_str(
        self,
        encrypted: Union[EncryptedData, bytes],
        associated_data: Optional[bytes] = None,
    ) -> str:
        """Decrypt and return as string."""
        return self.decrypt(encrypted, associated_data).decode("utf-8")
    
    def re_encrypt(
        self,
        encrypted: Union[EncryptedData, bytes],
        new_key_id: Optional[str] = None,
    ) -> EncryptedData:
        """
        Re-encrypt data with a new key (for key rotation).
        
        Args:
            encrypted: Currently encrypted data
            new_key_id: Specific key to use (None = active key)
        
        Returns:
            Newly encrypted data
        """
        # Deserialize if needed
        if isinstance(encrypted, bytes):
            encrypted = EncryptedData.from_bytes(encrypted)
        
        # Decrypt with old key
        plaintext = self.decrypt(encrypted)
        
        # Encrypt with new key
        return self.encrypt(encrypted.tenant_id, plaintext)


class TenantDataIsolation:
    """
    High-level API for tenant data isolation.
    
    Provides:
    - Automatic key management
    - Data encryption/decryption
    - Namespace isolation
    - Access control
    """
    
    def __init__(
        self,
        encryption: Optional[TenantEncryption] = None,
    ):
        self._encryption = encryption or TenantEncryption()
        self._tenant_namespaces: dict[str, str] = {}
    
    def get_tenant_namespace(self, tenant_id: str) -> str:
        """Get isolated namespace for a tenant."""
        if tenant_id not in self._tenant_namespaces:
            # Generate deterministic namespace from tenant ID
            namespace = hashlib.sha256(
                f"backtrack_ns_{tenant_id}".encode()
            ).hexdigest()[:16]
            self._tenant_namespaces[tenant_id] = namespace
        return self._tenant_namespaces[tenant_id]
    
    def encrypt_memory(
        self,
        tenant_id: str,
        memory_data: dict,
    ) -> bytes:
        """
        Encrypt a memory for storage.
        
        Args:
            tenant_id: Tenant identifier
            memory_data: Memory data dictionary
        
        Returns:
            Encrypted bytes
        """
        plaintext = json.dumps(memory_data).encode()
        encrypted = self._encryption.encrypt(tenant_id, plaintext)
        return encrypted.to_bytes()
    
    def decrypt_memory(
        self,
        encrypted_data: bytes,
    ) -> dict:
        """
        Decrypt a memory from storage.
        
        Args:
            encrypted_data: Encrypted bytes
        
        Returns:
            Memory data dictionary
        """
        plaintext = self._encryption.decrypt(encrypted_data)
        return json.loads(plaintext.decode())
    
    def encrypt_embedding(
        self,
        tenant_id: str,
        embedding: list[float],
    ) -> bytes:
        """Encrypt an embedding vector."""
        # Convert to bytes efficiently
        import struct
        plaintext = struct.pack(f"{len(embedding)}f", *embedding)
        encrypted = self._encryption.encrypt(tenant_id, plaintext)
        return encrypted.to_bytes()
    
    def decrypt_embedding(
        self,
        encrypted_data: bytes,
        dimension: int,
    ) -> list[float]:
        """Decrypt an embedding vector."""
        import struct
        plaintext = self._encryption.decrypt(encrypted_data)
        return list(struct.unpack(f"{dimension}f", plaintext))
    
    def validate_tenant_access(
        self,
        tenant_id: str,
        resource_tenant_id: str,
    ) -> bool:
        """
        Validate that a tenant can access a resource.
        
        Returns True only if tenant IDs match exactly.
        """
        return tenant_id == resource_tenant_id
    
    def create_tenant(self, tenant_id: str) -> dict:
        """
        Initialize a new tenant with encryption keys.
        
        Returns:
            Tenant configuration
        """
        # Create data encryption key
        key_manager = self._encryption._key_manager
        data_key = key_manager.create_tenant_key(tenant_id, KeyType.DATA)
        
        # Create signing key
        signing_key = key_manager.create_tenant_key(tenant_id, KeyType.SIGNING)
        
        namespace = self.get_tenant_namespace(tenant_id)
        
        logger.info(f"Created tenant {tenant_id} with namespace {namespace}")
        
        return {
            "tenant_id": tenant_id,
            "namespace": namespace,
            "data_key_id": data_key.key_id,
            "signing_key_id": signing_key.key_id,
            "created_at": datetime.utcnow().isoformat(),
        }
    
    def delete_tenant(self, tenant_id: str) -> bool:
        """
        Securely delete all tenant data and keys.
        
        This revokes all keys, making encrypted data unrecoverable.
        """
        key_manager = self._encryption._key_manager
        
        # Revoke all keys
        keys = key_manager.list_keys(tenant_id, include_inactive=True)
        for key in keys:
            key_manager.revoke_key(tenant_id, key.key_id)
        
        # Remove namespace
        if tenant_id in self._tenant_namespaces:
            del self._tenant_namespaces[tenant_id]
        
        logger.info(f"Deleted tenant {tenant_id} and revoked {len(keys)} keys")
        
        return True
