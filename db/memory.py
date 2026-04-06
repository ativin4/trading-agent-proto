import firebase_admin
from firebase_admin import firestore
import datetime
import uuid
from pydantic import BaseModel


def get_db():
    """Lazily initializes Firebase Admin and returns a Firestore client."""
    if not firebase_admin._apps:
        firebase_admin.initialize_app()
    return firestore.client()


def _serialize(value):
    if isinstance(value, BaseModel):
        return value.model_dump()
    if isinstance(value, dict):
        return {key: _serialize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    return value

def fetch_lessons_learned():
    """Fetches historically generated insights to inject into the Scout's prompt."""
    try:
        docs = get_db().collection("PostMortemInsights").limit(5).stream()
        return [doc.to_dict().get("lesson_learned") for doc in docs]
    except Exception as e:
        print(f"Failed to fetch memory: {e}")
        return []

def log_suggestion(data: dict):
    """Persists the Scout's actionable intelligence to Firestore."""
    try:
        doc_id = str(uuid.uuid4())
        payload = _serialize(dict(data))
        payload["suggestion_id"] = doc_id
        payload["timestamp"] = datetime.datetime.utcnow()
        payload["post_mortem_status"] = "pending"
        get_db().collection("TradeSuggestions").document(doc_id).set(payload)
    except Exception as e:
        print(f"Failed to write to DB: {e}")


def log_workflow_run(data: dict):
    """Persists workflow execution metadata for audit and later analysis."""
    try:
        doc_id = str(uuid.uuid4())
        payload = _serialize(dict(data))
        payload["workflow_run_id"] = doc_id
        payload["timestamp"] = datetime.datetime.utcnow()
        get_db().collection("WorkflowRuns").document(doc_id).set(payload)
    except Exception as e:
        print(f"Failed to write workflow run to DB: {e}")


def log_feature_snapshot(data: dict):
    """Persists normalized per-ticker feature snapshots for downstream analytics."""
    try:
        doc_id = str(uuid.uuid4())
        payload = _serialize(dict(data))
        payload["feature_snapshot_id"] = doc_id
        payload["timestamp"] = datetime.datetime.utcnow()
        get_db().collection("FeatureSnapshots").document(doc_id).set(payload)
    except Exception as e:
        print(f"Failed to write feature snapshot to DB: {e}")
