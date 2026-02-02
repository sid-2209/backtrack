"""
Backtrack SDK Configuration
"""

from pydantic import BaseModel, Field
from typing import Optional


class BacktrackConfig(BaseModel):
    """Configuration for Backtrack client."""
    
    # API settings
    api_key: str = Field(..., description="Backtrack API key")
    base_url: str = Field(
        default="https://api.backtrack.ai/v1",
        description="Backtrack API base URL"
    )
    
    # Request settings
    timeout: float = Field(
        default=30.0,
        description="Request timeout in seconds"
    )
    max_retries: int = Field(
        default=3,
        description="Maximum retry attempts"
    )
    
    # Visual memory settings
    default_extract_scene_graph: bool = Field(
        default=True,
        description="Extract scene graph by default"
    )
    default_multi_resolution: bool = Field(
        default=True,
        description="Store multi-resolution images by default"
    )
    
    # Debug
    debug: bool = Field(
        default=False,
        description="Enable debug logging"
    )
    
    class Config:
        extra = "forbid"
