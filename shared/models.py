"""Shared data models for the Observability Agent System."""

from pydantic import BaseModel
from typing import Optional, List, Any
from enum import Enum


class AgentType(str, Enum):
    """Types of agents in the system."""
    GRAFANA = "grafana"
    PROMETHEUS = "prometheus"
    ORCHESTRATOR = "orchestrator"


class ChatMessage(BaseModel):
    """A single message in a conversation."""
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    """Request model for chat endpoints."""
    message: str
    conversation_history: Optional[List[ChatMessage]] = []


class ChatResponse(BaseModel):
    """Response model for chat endpoints."""
    response: str
    agent_used: Optional[str] = None
    data: Optional[Any] = None
