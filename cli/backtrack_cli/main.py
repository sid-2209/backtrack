"""
Backtrack CLI

Command-line interface for Backtrack memory operations.
"""

import asyncio
import base64
import json
import os
import sys
from pathlib import Path
from typing import Optional

import click
import httpx
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.syntax import Syntax
from rich import print as rprint

console = Console()

# Configuration
DEFAULT_API_URL = "https://api.backtrack.ai/v1"
CONFIG_DIR = Path.home() / ".backtrack"
CONFIG_FILE = CONFIG_DIR / "config.json"


def get_config() -> dict:
    """Load configuration from file."""
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text())
    return {}


def save_config(config: dict):
    """Save configuration to file."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(config, indent=2))


def get_api_key() -> str:
    """Get API key from config or environment."""
    api_key = os.environ.get("BACKTRACK_API_KEY")
    if not api_key:
        config = get_config()
        api_key = config.get("api_key")
    if not api_key:
        console.print("[red]Error: No API key found. Run 'backtrack auth login' first.[/red]")
        sys.exit(1)
    return api_key


def get_api_url() -> str:
    """Get API URL from config or environment."""
    url = os.environ.get("BACKTRACK_API_URL")
    if not url:
        config = get_config()
        url = config.get("api_url", DEFAULT_API_URL)
    return url


def get_client() -> httpx.Client:
    """Create HTTP client with auth."""
    return httpx.Client(
        base_url=get_api_url(),
        headers={
            "Authorization": f"Bearer {get_api_key()}",
            "User-Agent": "backtrack-cli/0.1.0",
        },
        timeout=60.0,
    )


# =============================================================================
# Main CLI Group
# =============================================================================
@click.group()
@click.version_option(version="0.1.0", prog_name="backtrack")
def cli():
    """
    Backtrack CLI - Enterprise Memory Layer for VLM Agents
    
    Store, query, and manage visual memories for Vision Language AI agents.
    
    Get started:
    
      backtrack auth login
      backtrack store image.png --content "Dashboard analysis"
      backtrack query "Find charts with declining trends"
    """
    pass


# =============================================================================
# Auth Commands
# =============================================================================
@cli.group()
def auth():
    """Authentication commands."""
    pass


@auth.command()
@click.option("--api-key", prompt="API Key", help="Your Backtrack API key")
@click.option("--api-url", default=DEFAULT_API_URL, help="API URL (default: production)")
def login(api_key: str, api_url: str):
    """Configure API credentials."""
    # Validate the API key
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task(description="Validating API key...", total=None)
        
        try:
            client = httpx.Client(
                base_url=api_url,
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=10.0,
            )
            response = client.get("/health")
            response.raise_for_status()
        except Exception as e:
            console.print(f"[red]Error: Failed to validate API key: {e}[/red]")
            sys.exit(1)
    
    # Save configuration
    config = get_config()
    config["api_key"] = api_key
    config["api_url"] = api_url
    save_config(config)
    
    console.print("[green]✓ Successfully logged in![/green]")
    console.print(f"  API URL: {api_url}")


@auth.command()
def logout():
    """Remove stored credentials."""
    config = get_config()
    config.pop("api_key", None)
    save_config(config)
    console.print("[green]✓ Logged out successfully.[/green]")


@auth.command()
def status():
    """Show authentication status."""
    config = get_config()
    api_key = config.get("api_key") or os.environ.get("BACKTRACK_API_KEY")
    api_url = config.get("api_url", DEFAULT_API_URL)
    
    if api_key:
        masked_key = f"{api_key[:7]}...{api_key[-4:]}" if len(api_key) > 11 else "***"
        console.print(f"[green]✓ Authenticated[/green]")
        console.print(f"  API Key: {masked_key}")
        console.print(f"  API URL: {api_url}")
    else:
        console.print("[yellow]Not authenticated. Run 'backtrack auth login'[/yellow]")


# =============================================================================
# Store Commands
# =============================================================================
@cli.command()
@click.argument("file", type=click.Path(exists=True))
@click.option("--user-id", "-u", required=True, help="User identifier")
@click.option("--content", "-c", help="Text description of the visual")
@click.option("--metadata", "-m", multiple=True, help="Metadata as key=value pairs")
@click.option("--no-scene-graph", is_flag=True, help="Skip scene graph generation")
@click.option("--json-output", is_flag=True, help="Output raw JSON")
def store(
    file: str,
    user_id: str,
    content: Optional[str],
    metadata: tuple,
    no_scene_graph: bool,
    json_output: bool,
):
    """
    Store a visual memory.
    
    Examples:
    
      backtrack store dashboard.png -u user_123 -c "Q3 revenue analysis"
      backtrack store chart.jpg -u user_123 -m category=financial -m date=2026-02
    """
    file_path = Path(file)
    
    # Parse metadata
    meta_dict = {}
    for m in metadata:
        if "=" in m:
            key, value = m.split("=", 1)
            meta_dict[key] = value
    
    # Read and encode image
    image_data = file_path.read_bytes()
    image_base64 = base64.b64encode(image_data).decode()
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task(description="Uploading...", total=None)
        
        client = get_client()
        response = client.post(
            "/memories",
            json={
                "user_id": user_id,
                "image_base64": image_base64,
                "content": content or "",
                "extract_scene_graph": not no_scene_graph,
                "metadata": meta_dict,
            },
        )
        
        progress.update(task, description="Processing...")
    
    if response.status_code >= 400:
        console.print(f"[red]Error: {response.text}[/red]")
        sys.exit(1)
    
    result = response.json()
    
    if json_output:
        console.print(Syntax(json.dumps(result, indent=2), "json"))
    else:
        console.print("[green]✓ Memory stored successfully![/green]")
        console.print(f"  ID: {result.get('id')}")
        console.print(f"  User: {result.get('user_id')}")
        if result.get('objects'):
            console.print(f"  Objects detected: {len(result['objects'])}")
        if result.get('scene_graph'):
            console.print(f"  Scene graph: ✓")


# =============================================================================
# Query Commands
# =============================================================================
@cli.command()
@click.argument("text")
@click.option("--user-id", "-u", required=True, help="User identifier")
@click.option("--limit", "-n", default=10, help="Number of results")
@click.option("--include-graph", is_flag=True, help="Include scene graphs")
@click.option("--json-output", is_flag=True, help="Output raw JSON")
def query(
    text: str,
    user_id: str,
    limit: int,
    include_graph: bool,
    json_output: bool,
):
    """
    Query visual memories by text.
    
    Examples:
    
      backtrack query "charts with declining trends" -u user_123
      backtrack query "error messages" -u user_123 -n 5
    """
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task(description="Searching...", total=None)
        
        client = get_client()
        response = client.post(
            "/memories/query",
            json={
                "user_id": user_id,
                "text": text,
                "top_k": limit,
                "include_scene_graph": include_graph,
            },
        )
    
    if response.status_code >= 400:
        console.print(f"[red]Error: {response.text}[/red]")
        sys.exit(1)
    
    result = response.json()
    results = result.get("results", [])
    
    if json_output:
        console.print(Syntax(json.dumps(result, indent=2), "json"))
    else:
        if not results:
            console.print("[yellow]No matching memories found.[/yellow]")
            return
        
        table = Table(title=f"Query Results ({len(results)} found)")
        table.add_column("ID", style="cyan")
        table.add_column("Content", max_width=40)
        table.add_column("Score", justify="right")
        table.add_column("Objects")
        table.add_column("Created")
        
        for r in results:
            memory = r.get("memory", {})
            objects = memory.get("objects", [])
            object_labels = ", ".join([o.get("label", "") for o in objects[:3]])
            if len(objects) > 3:
                object_labels += f"... (+{len(objects)-3})"
            
            table.add_row(
                memory.get("id", "")[:12],
                (memory.get("content") or "")[:40],
                f"{r.get('similarity', 0):.3f}",
                object_labels or "-",
                memory.get("created_at", "")[:10],
            )
        
        console.print(table)
        console.print(f"\nQuery time: {result.get('query_time_ms', 0)}ms")


# =============================================================================
# Similar Command
# =============================================================================
@cli.command()
@click.argument("file", type=click.Path(exists=True))
@click.option("--user-id", "-u", required=True, help="User identifier")
@click.option("--limit", "-n", default=10, help="Number of results")
@click.option("--min-similarity", default=0.5, help="Minimum similarity threshold")
@click.option("--json-output", is_flag=True, help="Output raw JSON")
def similar(
    file: str,
    user_id: str,
    limit: int,
    min_similarity: float,
    json_output: bool,
):
    """
    Find visually similar memories.
    
    Examples:
    
      backtrack similar reference.png -u user_123
      backtrack similar chart.jpg -u user_123 --min-similarity 0.8
    """
    file_path = Path(file)
    image_data = file_path.read_bytes()
    image_base64 = base64.b64encode(image_data).decode()
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task(description="Finding similar...", total=None)
        
        client = get_client()
        response = client.post(
            "/memories/similar",
            json={
                "user_id": user_id,
                "reference_image_base64": image_base64,
                "top_k": limit,
                "min_similarity": min_similarity,
            },
        )
    
    if response.status_code >= 400:
        console.print(f"[red]Error: {response.text}[/red]")
        sys.exit(1)
    
    result = response.json()
    results = result.get("results", [])
    
    if json_output:
        console.print(Syntax(json.dumps(result, indent=2), "json"))
    else:
        if not results:
            console.print("[yellow]No similar memories found.[/yellow]")
            return
        
        table = Table(title=f"Similar Memories ({len(results)} found)")
        table.add_column("ID", style="cyan")
        table.add_column("Content", max_width=40)
        table.add_column("Similarity", justify="right")
        
        for r in results:
            memory = r.get("memory", {})
            table.add_row(
                memory.get("id", "")[:12],
                (memory.get("content") or "")[:40],
                f"{r.get('similarity', 0):.1%}",
            )
        
        console.print(table)


# =============================================================================
# Video Commands
# =============================================================================
@cli.group()
def video():
    """Video memory commands."""
    pass


@video.command("store")
@click.argument("file", type=click.Path(exists=True))
@click.option("--user-id", "-u", required=True, help="User identifier")
@click.option("--content", "-c", help="Text description")
@click.option("--keyframe-interval", default=2.0, help="Seconds between keyframes")
@click.option("--json-output", is_flag=True, help="Output raw JSON")
def video_store(
    file: str,
    user_id: str,
    content: Optional[str],
    keyframe_interval: float,
    json_output: bool,
):
    """
    Store a video memory.
    
    Examples:
    
      backtrack video store recording.mp4 -u user_123
      backtrack video store demo.mp4 -u user_123 --keyframe-interval 5
    """
    file_path = Path(file)
    file_size = file_path.stat().st_size
    
    console.print(f"Uploading {file_path.name} ({file_size / 1024 / 1024:.1f} MB)...")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task(description="Uploading...", total=None)
        
        client = get_client()
        with open(file_path, "rb") as f:
            response = client.post(
                "/videos",
                files={"video": (file_path.name, f)},
                data={
                    "user_id": user_id,
                    "content": content or "",
                    "extract_keyframes": "true",
                    "generate_scene_graphs": "true",
                    "keyframe_interval_sec": str(keyframe_interval),
                },
                timeout=300.0,  # 5 minutes for large videos
            )
    
    if response.status_code >= 400:
        console.print(f"[red]Error: {response.text}[/red]")
        sys.exit(1)
    
    result = response.json()
    
    if json_output:
        console.print(Syntax(json.dumps(result, indent=2), "json"))
    else:
        console.print("[green]✓ Video processing started![/green]")
        console.print(f"  Video ID: {result.get('video_id')}")
        console.print(f"  Status: {result.get('status')}")


@video.command("moments")
@click.argument("video_id")
@click.argument("query_text")
@click.option("--user-id", "-u", required=True, help="User identifier")
@click.option("--limit", "-n", default=10, help="Number of results")
@click.option("--json-output", is_flag=True, help="Output raw JSON")
def video_moments(
    video_id: str,
    query_text: str,
    user_id: str,
    limit: int,
    json_output: bool,
):
    """
    Find moments in a video.
    
    Examples:
    
      backtrack video moments vid_123 "error message appeared" -u user_123
    """
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task(description="Searching...", total=None)
        
        client = get_client()
        response = client.post(
            f"/videos/{video_id}/moments",
            json={
                "user_id": user_id,
                "query": query_text,
                "top_k": limit,
            },
        )
    
    if response.status_code >= 400:
        console.print(f"[red]Error: {response.text}[/red]")
        sys.exit(1)
    
    result = response.json()
    moments = result.get("moments", [])
    
    if json_output:
        console.print(Syntax(json.dumps(result, indent=2), "json"))
    else:
        if not moments:
            console.print("[yellow]No matching moments found.[/yellow]")
            return
        
        table = Table(title=f"Video Moments ({len(moments)} found)")
        table.add_column("Time", style="cyan")
        table.add_column("Frame")
        table.add_column("Score", justify="right")
        table.add_column("Context")
        
        for m in moments:
            timestamp_sec = m.get("timestamp_ms", 0) / 1000
            mins = int(timestamp_sec // 60)
            secs = int(timestamp_sec % 60)
            
            table.add_row(
                f"{mins:02d}:{secs:02d}",
                str(m.get("frame_number", "")),
                f"{m.get('score', 0):.3f}",
                (m.get("context") or "")[:30],
            )
        
        console.print(table)


# =============================================================================
# Delete Command
# =============================================================================
@cli.command()
@click.argument("memory_id")
@click.option("--user-id", "-u", required=True, help="User identifier")
@click.option("--force", "-f", is_flag=True, help="Skip confirmation")
def delete(memory_id: str, user_id: str, force: bool):
    """
    Delete a memory.
    
    Examples:
    
      backtrack delete mem_abc123 -u user_123
      backtrack delete mem_abc123 -u user_123 --force
    """
    if not force:
        if not click.confirm(f"Delete memory {memory_id}?"):
            console.print("[yellow]Cancelled.[/yellow]")
            return
    
    client = get_client()
    response = client.delete(f"/memories/{memory_id}", params={"user_id": user_id})
    
    if response.status_code >= 400:
        console.print(f"[red]Error: {response.text}[/red]")
        sys.exit(1)
    
    console.print(f"[green]✓ Memory {memory_id} deleted.[/green]")


# =============================================================================
# Config Commands
# =============================================================================
@cli.group()
def config():
    """Configuration commands."""
    pass


@config.command("show")
def config_show():
    """Show current configuration."""
    cfg = get_config()
    if cfg:
        console.print(Syntax(json.dumps(cfg, indent=2), "json"))
    else:
        console.print("[yellow]No configuration found.[/yellow]")


@config.command("set")
@click.argument("key")
@click.argument("value")
def config_set(key: str, value: str):
    """Set a configuration value."""
    cfg = get_config()
    cfg[key] = value
    save_config(cfg)
    console.print(f"[green]✓ Set {key}={value}[/green]")


@config.command("path")
def config_path():
    """Show configuration file path."""
    console.print(str(CONFIG_FILE))


# =============================================================================
# Entry Point
# =============================================================================
def main():
    """CLI entry point."""
    cli()


if __name__ == "__main__":
    main()
