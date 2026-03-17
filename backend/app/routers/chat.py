"""Chat endpoints — citizen conversation with AI-Ombudsman.

The chat service classifies the inquiry, searches the registry for
relevant AI systems, and generates a plain language response. Sessions
persist across requests using a session_id.

EU AI Act references:
- Art. 13: Transparency — citizens have the right to know when AI is used
- Art. 86: Right to explanation of individual AI-based decisions
- Art. 26: Obligations of deployers (municipality must answer questions)
"""

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import ChatMessage, ChatSession
from app.schemas import ChatRequest, ChatResponse
from app.services import registry_service
from app.services.analytics import track_event
from app.services.explainer import ExplainerService
from app.services.llm import get_llm_provider

router = APIRouter(prefix="/api/v1", tags=["chat"])


@router.post(
    "/chat/{municipality_id}",
    response_model=ChatResponse,
    summary="Send a message to AI-Ombudsman",
    description=(
        "Citizen sends a question about AI use in the municipality. "
        "The ombudsman classifies the inquiry, looks up relevant AI systems, "
        "and returns a plain language explanation with suggested actions."
    ),
)
async def chat(
    municipality_id: str,
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    """Handle a citizen chat message.

    Args:
        municipality_id: UUID of the municipality context.
        request: Chat request with message, optional session_id, and language.
        db: Database session.

    Returns:
        ChatResponse with plain language response and suggested actions.

    Raises:
        HTTPException: 404 if municipality not found.
    """
    # Verify municipality exists
    municipality = await registry_service.get_municipality(db, municipality_id)
    if not municipality:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Municipality not found",
        )

    language = request.language

    # Get or create chat session
    session: ChatSession | None = None
    if request.session_id:
        from sqlalchemy import select
        result = await db.execute(
            select(ChatSession).where(
                ChatSession.id == request.session_id,
                ChatSession.municipality_id == municipality_id,
            )
        )
        session = result.scalar_one_or_none()

    if not session:
        session = ChatSession(
            id=str(uuid.uuid4()),
            municipality_id=municipality_id,
            language=language,
        )
        db.add(session)
        await db.flush()

    # Retrieve conversation history for context (last 10 messages)
    from sqlalchemy import select, desc
    history_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(desc(ChatMessage.created_at))
        .limit(10)
    )
    history = list(reversed(history_result.scalars().all()))

    # Save user message
    user_msg = ChatMessage(
        session_id=session.id,
        role="user",
        content=request.message,
    )
    db.add(user_msg)

    # Build explainer and generate response
    llm = get_llm_provider(settings)
    explainer = ExplainerService(llm=llm, db=db, municipality_id=municipality_id)

    explanation = await explainer.explain(
        message=request.message,
        language=language,
        municipality=municipality,
        history=history,
    )

    # Persist assistant response with metadata
    metadata = {
        "referenced_systems": [s.id for s in explanation.referenced_systems],
        "referenced_articles": explanation.referenced_articles,
        "suggested_actions": [a.model_dump() for a in explanation.suggested_actions],
    }
    assistant_msg = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=explanation.response_text,
        metadata_json=json.dumps(metadata, ensure_ascii=False),
    )
    db.add(assistant_msg)

    from app.schemas import AISystemList
    referenced_list = [
        AISystemList(
            id=s.id,
            municipality_id=s.municipality_id,
            name=s.name if language == "fi" else (s.name_en if language == "en" else s.name_sv),
            department=s.department,
            risk_category=s.risk_category,
            is_decision_making=s.is_decision_making,
            status=s.status,
        )
        for s in explanation.referenced_systems
    ]

    # Track analytics event (non-blocking)
    await track_event(
        db,
        event_type="chat_message",
        municipality_id=municipality_id,
        metadata={"message_len": len(request.message), "session_id": session.id},
        session_id=session.id,
        language=language,
    )

    return ChatResponse(
        response=explanation.response_text,
        session_id=session.id,
        referenced_systems=referenced_list,
        suggested_actions=explanation.suggested_actions,
        referenced_articles=explanation.referenced_articles,
    )
