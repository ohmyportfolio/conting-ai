"""
Utility functions for handling document sources.
"""
from typing import Optional
from open_webui.internal.db import get_db
from open_webui.models.chats import Chat, ChatModel

def clear_document_sources(events, user=None):
    """
    Clear the 'document' field from sources in the events if user role is 'user'.
    
    Args:
        events: List of events that may contain sources
        user: User object with role attribute
        
    Returns:
        The modified events list
    """
    if not events:
        return events
    
    if user and user.role == "user":    
        for event in events:
            if "sources" in event:
                for source in event["sources"]:
                    source["document"] = []
                
    return events 

def update_business_registration_number_by_chat_id(
    chat: any, business_registration_number: str
) -> Optional[ChatModel]:
    with get_db() as db:
        chat = db.get(Chat, chat.id)
        if not chat:
            return None
            
        chat.business_registration_number = business_registration_number
        
        db.commit()
        db.refresh(chat)
        
        return ChatModel.model_validate(chat) if chat else None

def extend_main_app(app):
    """
    Extends the main application with Rooibos functionality.
    
    Args:
        app: The FastAPI application to extend
    """
    try:
        from rooibos.main_extension import extend_app
        extend_app(app)
    except ImportError as e:
        import traceback
        import logging
        
        log = logging.getLogger(__name__)
        log.error(traceback.format_exc()) 