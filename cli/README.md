# Backtrack CLI

Command-line interface for Backtrack - Enterprise Memory Layer for Vision Language AI Agents.

## Installation

```bash
# From PyPI
pip install backtrack-cli

# With Homebrew (macOS)
brew install backtrack-cli

# From source
pip install -e cli/
```

## Quick Start

```bash
# Configure credentials
backtrack auth login --api-key bt_your_api_key

# Store a visual memory
backtrack store dashboard.png -u user_123 -c "Q3 revenue dashboard"

# Query memories
backtrack query "charts with declining trends" -u user_123

# Find similar visuals
backtrack similar reference.png -u user_123

# Video operations
backtrack video store recording.mp4 -u user_123
backtrack video moments vid_123 "error appeared" -u user_123
```

## Commands

### Authentication

```bash
backtrack auth login     # Configure API credentials
backtrack auth logout    # Remove stored credentials
backtrack auth status    # Show authentication status
```

### Visual Memory

```bash
backtrack store <file> -u <user_id> [options]
    -c, --content TEXT         Text description
    -m, --metadata KEY=VALUE   Metadata (repeatable)
    --no-scene-graph           Skip scene graph generation
    --json-output              Output raw JSON

backtrack query <text> -u <user_id> [options]
    -n, --limit INT            Number of results (default: 10)
    --include-graph            Include scene graphs
    --json-output              Output raw JSON

backtrack similar <file> -u <user_id> [options]
    -n, --limit INT            Number of results
    --min-similarity FLOAT     Minimum similarity (default: 0.5)
    --json-output              Output raw JSON

backtrack delete <memory_id> -u <user_id> [options]
    -f, --force                Skip confirmation
```

### Video Memory

```bash
backtrack video store <file> -u <user_id> [options]
    -c, --content TEXT              Text description
    --keyframe-interval FLOAT       Seconds between keyframes
    --json-output                   Output raw JSON

backtrack video moments <video_id> <query> -u <user_id> [options]
    -n, --limit INT            Number of results
    --json-output              Output raw JSON
```

### Configuration

```bash
backtrack config show    # Show current configuration
backtrack config set KEY VALUE  # Set a configuration value
backtrack config path    # Show configuration file path
```

## Environment Variables

- `BACKTRACK_API_KEY` - API key (overrides config file)
- `BACKTRACK_API_URL` - API URL (default: https://api.backtrack.ai/v1)

## Configuration File

Configuration is stored at `~/.backtrack/config.json`:

```json
{
  "api_key": "bt_...",
  "api_url": "https://api.backtrack.ai/v1"
}
```

## Examples

### Store with metadata

```bash
backtrack store chart.png -u user_123 \
    -c "Revenue by region" \
    -m category=financial \
    -m quarter=Q3 \
    -m year=2026
```

### Query with JSON output

```bash
backtrack query "error messages" -u user_123 --json-output | jq '.results[0]'
```

### Batch processing with shell

```bash
# Store all images in a directory
for img in ./images/*.png; do
    backtrack store "$img" -u user_123 -c "Batch upload"
done
```

## License

Apache 2.0
