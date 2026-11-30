"""Native startup check shared by both architecture runners."""

import sys
from pathlib import Path
from agentnix.agents.registry import agent_id, get
from agentnix.updates.builder import Builder

Builder().check(Path(sys.argv[2]), get(agent_id(sys.argv[1])))
print(f"{sys.argv[1]} startup passed")
