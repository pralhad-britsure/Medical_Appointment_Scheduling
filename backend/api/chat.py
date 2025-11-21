from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any
import uuid

from backend.models.schemas import ChatRequest, ChatResponse
from backend.agent.scheduling_agent import SchedulingAgent
import os

router = APIRouter()

# Initialize agent (singleton)
_agent = None


def get_agent() -> SchedulingAgent:
    """Get or create scheduling agent instance"""
    global _agent
    if _agent is None:
        _agent = SchedulingAgent(
            llm_provider=os.getenv("LLM_PROVIDER", "openai"),
            llm_model=os.getenv("LLM_MODEL", "gpt-4-turbo"),
            api_key=os.getenv("OPENAI_API_KEY")
        )
    return _agent


@router.post("/chat", response_model=ChatResponse)
async def chat(
        request: ChatRequest,
        agent: SchedulingAgent = Depends(get_agent)
) -> ChatResponse:

    try:
        # Generate or use existing session ID
        session_id = request.session_id or str(uuid.uuid4())

        # Process message through agent
        result = agent.process_message(
            message=request.message,
            session_id=session_id
        )

        return ChatResponse(
            response=result["response"],
            session_id=session_id,
            action_data=result.get("state")
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing message: {str(e)}"
        )


@router.post("/chat/reset")
async def reset_session(
        session_id: str,
        agent: SchedulingAgent = Depends(get_agent)
) -> Dict[str, str]:
    try:
        if session_id in agent.sessions:
            del agent.sessions[session_id]

        return {"message": "Session reset successfully", "session_id": session_id}

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error resetting session: {str(e)}"
        )


@router.get("/chat/session/{session_id}")
async def get_session(
        session_id: str,
        agent: SchedulingAgent = Depends(get_agent)
) -> Dict[str, Any]:
    try:
        if session_id not in agent.sessions:
            raise HTTPException(status_code=404, detail="Session not found")

        session = agent.sessions[session_id]

        return {
            "session_id": session_id,
            "state": session["state"].dict(),
            "message_count": len(session["conversation_history"]),
            "conversation": [
                {
                    "role": msg.role,
                    "content": msg.content,
                    "timestamp": msg.timestamp.isoformat() if msg.timestamp else None
                }
                for msg in session["conversation_history"]
            ]
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving session: {str(e)}"
        )