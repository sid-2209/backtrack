# CrewAI Integration for Backtrack

VLM-native memory and tools for CrewAI multi-agent systems.

## Installation

```bash
pip install crewai-backtrack
```

## Quick Start

### Crew Memory

```python
from crewai import Crew, Agent, Task
from crewai_backtrack import BacktrackCrewMemory

# Create shared memory for the crew
memory = BacktrackCrewMemory(
    api_key="bt_...",
    user_id="user_123",
    crew_id="research_crew",
)

# Create agents
researcher = Agent(
    role="Visual Researcher",
    goal="Research and catalog visual data",
    backstory="Expert at analyzing images and diagrams",
)

analyst = Agent(
    role="Data Analyst", 
    goal="Analyze visual patterns",
    backstory="Expert at extracting insights from visuals",
)

# Create crew with shared memory
crew = Crew(
    agents=[researcher, analyst],
    tasks=[...],
    memory=memory.long_term,
)
```

### Agent Memory

```python
from crewai_backtrack import BacktrackAgentMemory

# Individual agent memory
memory = BacktrackAgentMemory(
    api_key="bt_...",
    user_id="user_123",
    agent_name="researcher",
    crew_id="research_crew",
)

# Record observations
memory.observe(
    content="Found quarterly revenue chart",
    image=chart_bytes,
)

# Recall relevant memories
memories = memory.recall("revenue trends")
```

### Tools

```python
from crewai_backtrack import backtrack_tools, VisualMemoryTool

# Get all tools
tools = backtrack_tools(
    api_key="bt_...",
    user_id="user_123",
)

# Or individual tools
visual_tool = VisualMemoryTool(
    api_key="bt_...",
    user_id="user_123",
)

# Create agent with tools
agent = Agent(
    role="Visual Analyst",
    tools=tools,
    ...
)
```

## Components

### Memory Classes
- `BacktrackCrewMemory` - Shared memory for entire crew
- `BacktrackAgentMemory` - Individual agent memory

### Tools
- `VisualMemoryTool` - Store and query visual memories
- `SceneGraphTool` - Spatial relationship queries
- `VideoMemoryTool` - Video moment search
- `AttentionAnalysisTool` - VLM attention analysis

## Example: Visual Research Crew

```python
from crewai import Crew, Agent, Task
from crewai_backtrack import BacktrackCrewMemory, backtrack_tools

# Setup
api_key = "bt_..."
user_id = "user_123"

memory = BacktrackCrewMemory(
    api_key=api_key,
    user_id=user_id,
    crew_id="visual_research",
)

tools = backtrack_tools(api_key, user_id)

# Agents
collector = Agent(
    role="Visual Collector",
    goal="Collect and catalog visual data from sources",
    tools=tools,
    backstory="Expert at finding and organizing visual information",
)

analyzer = Agent(
    role="Visual Analyzer",
    goal="Analyze visual patterns and extract insights",
    tools=tools,
    backstory="Expert at interpreting charts, diagrams, and images",
)

reporter = Agent(
    role="Report Generator",
    goal="Create comprehensive visual reports",
    tools=tools,
    backstory="Expert at synthesizing visual data into reports",
)

# Tasks
collect_task = Task(
    description="Collect all relevant charts and diagrams",
    agent=collector,
)

analyze_task = Task(
    description="Analyze spatial relationships in collected visuals",
    agent=analyzer,
)

report_task = Task(
    description="Generate report with visual insights",
    agent=reporter,
)

# Crew
crew = Crew(
    agents=[collector, analyzer, reporter],
    tasks=[collect_task, analyze_task, report_task],
    memory=memory.long_term,
    verbose=True,
)

result = crew.kickoff()
```

## License

Apache 2.0
