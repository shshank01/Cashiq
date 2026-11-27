"""
Component 8: Model Registry
Maintains model versions, metadata, hyperparameters, and active status
for Categorizer, Anomaly Detector, and Cash Flow Forecaster models.
"""

from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc

from app.models.ml_ground_truth import MLModelRegistryEntry


class ModelRegistry:
    def __init__(self):
        # Default in-memory active versions
        self._active_versions = {
            "categorizer": "v1.3.0-context-tfidf-logreg",
            "anomaly_detector": "v3.0.0-business-context-multivariate",
            "forecaster": "v1.0.0-exponential-smoothing-holtwinters"
        }

    def get_active_version(self, model_name: str) -> str:
        return self._active_versions.get(model_name, "v1.0.0")

    def set_active_version(self, model_name: str, version: str):
        self._active_versions[model_name] = version

    async def get_persisted_active_version(
        self,
        db: AsyncSession,
        model_name: str,
        workspace_id: Optional[str] = None
    ) -> str:
        """Retrieves active version from persisted database entries, syncing in-memory cache."""
        q = select(MLModelRegistryEntry).where(
            MLModelRegistryEntry.model_name == model_name,
            MLModelRegistryEntry.status == "active"
        )
        if workspace_id:
            q = q.where(
                (MLModelRegistryEntry.workspace_id == workspace_id) | (MLModelRegistryEntry.workspace_id.is_(None))
            )
        q = q.order_by(desc(MLModelRegistryEntry.created_at)).limit(1)

        res = await db.execute(q)
        entry = res.scalar_one_or_none()
        if entry and entry.model_version:
            self._active_versions[model_name] = entry.model_version
            return entry.model_version
        return self._active_versions.get(model_name, "v1.0.0")

    async def set_active_version_in_db(
        self,
        db: AsyncSession,
        model_name: str,
        version: str,
        workspace_id: Optional[str] = None
    ) -> bool:
        """Persists the active status of a model version in database and updates in-memory registry."""
        prev_q = select(MLModelRegistryEntry).where(
            MLModelRegistryEntry.model_name == model_name,
            MLModelRegistryEntry.status == "active"
        )
        if workspace_id:
            prev_q = prev_q.where(MLModelRegistryEntry.workspace_id == workspace_id)
        
        prev_res = await db.execute(prev_q)
        for prev in prev_res.scalars().all():
            prev.status = "archived"

        target_q = select(MLModelRegistryEntry).where(
            MLModelRegistryEntry.model_name == model_name,
            MLModelRegistryEntry.model_version == version
        )
        if workspace_id:
            target_q = target_q.where(MLModelRegistryEntry.workspace_id == workspace_id)
        target_res = await db.execute(target_q)
        target_entry = target_res.scalar_one_or_none()

        if target_entry:
            target_entry.status = "active"
        else:
            target_entry = MLModelRegistryEntry(
                workspace_id=workspace_id,
                model_name=model_name,
                model_version=version,
                status="active",
                metrics_json="{}",
                parameters_json="{}",
                created_at=datetime.now(timezone.utc)
            )
            db.add(target_entry)

        await db.commit()
        self.set_active_version(model_name, version)
        return True

    async def register_model(
        self,
        db: AsyncSession,
        model_name: str,
        model_version: str,
        metrics: Dict[str, Any],
        parameters: Optional[Dict[str, Any]] = None,
        workspace_id: Optional[str] = None,
        status: str = "active"
    ) -> Dict[str, Any]:
        """Registers a new model version in the database registry, updating active persistence."""
        if status == "active":
            # Archive previous active versions for this model in database
            prev_q = select(MLModelRegistryEntry).where(
                MLModelRegistryEntry.model_name == model_name,
                MLModelRegistryEntry.status == "active"
            )
            if workspace_id:
                prev_q = prev_q.where(MLModelRegistryEntry.workspace_id == workspace_id)
            prev_res = await db.execute(prev_q)
            for prev in prev_res.scalars().all():
                prev.status = "archived"

        entry = MLModelRegistryEntry(
            workspace_id=workspace_id,
            model_name=model_name,
            model_version=model_version,
            status=status,
            metrics_json=json.dumps(metrics),
            parameters_json=json.dumps(parameters or {}),
            created_at=datetime.now(timezone.utc)
        )
        db.add(entry)
        await db.commit()
        await db.refresh(entry)

        if status == "active":
            self.set_active_version(model_name, model_version)

        return {
            "id": entry.id,
            "model_name": entry.model_name,
            "model_version": entry.model_version,
            "status": entry.status,
            "created_at": entry.created_at.isoformat()
        }

    async def list_models(
        self,
        db: AsyncSession,
        model_name: Optional[str] = None,
        workspace_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Lists registered models and versions."""
        q = select(MLModelRegistryEntry)
        if model_name:
            q = q.where(MLModelRegistryEntry.model_name == model_name)
        if workspace_id:
            q = q.where(MLModelRegistryEntry.workspace_id == workspace_id)
        q = q.order_by(desc(MLModelRegistryEntry.created_at)).limit(50)

        res = await db.execute(q)
        items = res.scalars().all()
        return [
            {
                "id": m.id,
                "model_name": m.model_name,
                "model_version": m.model_version,
                "status": m.status,
                "metrics": json.loads(m.metrics_json) if m.metrics_json else {},
                "parameters": json.loads(m.parameters_json) if m.parameters_json else {},
                "created_at": m.created_at.isoformat() if m.created_at else None
            }
            for m in items
        ]


model_registry = ModelRegistry()
