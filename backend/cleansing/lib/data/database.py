"""
CleansingDB - Supabaseデータアクセス層
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
import pandas as pd


class CleansingDB:
    """クレンジングアプリ用のDB操作クラス"""

    def __init__(self, supabase_client):
        self.client = supabase_client

    # ========== Projects ==========

    def create_project(
        self,
        name: str,
        description: str = None,
        settings: dict = None
    ) -> Optional[dict]:
        """新規プロジェクト作成"""
        data = {
            "name": name,
            "description": description,
            "settings": settings or {},
            "created_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_projects").insert(data).execute()
        return result.data[0] if result.data else None

    def get_projects(
        self,
        status: str = "active",
        limit: int = 50
    ) -> List[dict]:
        """プロジェクト一覧取得"""
        result = self.client.table("cleansing_projects")\
            .select("*")\
            .eq("status", status)\
            .order("updated_at", desc=True)\
            .limit(limit)\
            .execute()
        return result.data or []

    def get_project(self, project_id: str) -> Optional[dict]:
        """プロジェクト詳細取得"""
        result = self.client.table("cleansing_projects")\
            .select("*")\
            .eq("id", project_id)\
            .single()\
            .execute()
        return result.data

    def update_project(
        self,
        project_id: str,
        **kwargs
    ) -> Optional[dict]:
        """プロジェクト更新"""
        result = self.client.table("cleansing_projects")\
            .update(kwargs)\
            .eq("id", project_id)\
            .execute()
        return result.data[0] if result.data else None

    def archive_project(self, project_id: str) -> bool:
        """プロジェクトアーカイブ"""
        result = self.client.table("cleansing_projects")\
            .update({"status": "archived"})\
            .eq("id", project_id)\
            .execute()
        return bool(result.data)

    # ========== Datasets ==========

    def save_dataset(
        self,
        project_id: str,
        name: str,
        df: pd.DataFrame,
        dataset_type: str = "current",
        file_name: str = None
    ) -> Optional[dict]:
        """データセット情報保存（メタデータのみ）"""
        metadata = df_to_metadata(df, file_name)
        data = {
            "project_id": project_id,
            "name": name,
            "file_name": metadata.get("file_name"),
            "row_count": metadata.get("row_count"),
            "column_count": metadata.get("column_count"),
            "columns_info": metadata.get("columns_info"),
            "statistics": metadata.get("statistics"),
            "dataset_type": dataset_type,
            "upload_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_datasets").insert(data).execute()
        return result.data[0] if result.data else None

    def get_datasets(
        self,
        project_id: str,
        dataset_type: str = None
    ) -> List[dict]:
        """データセット一覧取得"""
        query = self.client.table("cleansing_datasets")\
            .select("*")\
            .eq("project_id", project_id)

        if dataset_type:
            query = query.eq("dataset_type", dataset_type)

        result = query.order("upload_at", desc=True).execute()
        return result.data or []

    def get_dataset(self, dataset_id: str) -> Optional[dict]:
        """データセット取得"""
        result = self.client.table("cleansing_datasets")\
            .select("*")\
            .eq("id", dataset_id)\
            .single()\
            .execute()
        return result.data

    def update_profiling_result(
        self,
        dataset_id: str,
        profiling_result: dict
    ) -> bool:
        """プロファイリング結果更新"""
        result = self.client.table("cleansing_datasets")\
            .update({"profiling_result": profiling_result})\
            .eq("id", dataset_id)\
            .execute()
        return bool(result.data)

    # ========== Recipes ==========

    def save_recipe(
        self,
        project_id: str,
        name: str,
        steps: List[dict],
        description: str = None
    ) -> Optional[dict]:
        """レシピ保存（自動バージョニング）"""
        # 既存レシピのバージョンを確認
        existing = self.client.table("cleansing_recipes")\
            .select("version")\
            .eq("project_id", project_id)\
            .eq("name", name)\
            .order("version", desc=True)\
            .limit(1)\
            .execute()

        version = 1
        if existing.data:
            version = existing.data[0]["version"] + 1

        data = {
            "project_id": project_id,
            "name": name,
            "description": description,
            "version": version,
            "steps": steps,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_recipes").insert(data).execute()
        return result.data[0] if result.data else None

    def get_recipes(
        self,
        project_id: str,
        active_only: bool = True
    ) -> List[dict]:
        """レシピ一覧取得"""
        query = self.client.table("cleansing_recipes")\
            .select("*")\
            .eq("project_id", project_id)

        if active_only:
            query = query.eq("is_active", True)

        result = query.order("updated_at", desc=True).execute()
        return result.data or []

    def get_recipe(self, recipe_id: str) -> Optional[dict]:
        """レシピ取得"""
        result = self.client.table("cleansing_recipes")\
            .select("*")\
            .eq("id", recipe_id)\
            .single()\
            .execute()
        return result.data

    def get_latest_recipe(
        self,
        project_id: str,
        name: str
    ) -> Optional[dict]:
        """最新バージョンのレシピ取得"""
        result = self.client.table("cleansing_recipes")\
            .select("*")\
            .eq("project_id", project_id)\
            .eq("name", name)\
            .eq("is_active", True)\
            .order("version", desc=True)\
            .limit(1)\
            .execute()
        return result.data[0] if result.data else None

    def deactivate_recipe(self, recipe_id: str) -> bool:
        """レシピ非活性化"""
        result = self.client.table("cleansing_recipes")\
            .update({"is_active": False})\
            .eq("id", recipe_id)\
            .execute()
        return bool(result.data)

    # ========== Recipe History ==========

    def record_execution(
        self,
        recipe_id: str,
        dataset_id: str,
        execution_time_ms: int,
        status: str,
        rows_processed: int,
        rows_affected: int,
        errors: List[dict] = None
    ) -> Optional[dict]:
        """実行履歴記録"""
        data = {
            "recipe_id": recipe_id,
            "dataset_id": dataset_id,
            "executed_at": datetime.now().isoformat(),
            "execution_time_ms": execution_time_ms,
            "status": status,
            "rows_processed": rows_processed,
            "rows_affected": rows_affected,
            "errors": errors
        }
        result = self.client.table("cleansing_recipe_history").insert(data).execute()

        # レシピの適用カウント更新
        self.client.rpc("increment_recipe_apply_count", {"p_recipe_id": recipe_id}).execute()

        return result.data[0] if result.data else None

    def get_execution_history(
        self,
        recipe_id: str = None,
        project_id: str = None,
        limit: int = 100
    ) -> List[dict]:
        """実行履歴取得"""
        if recipe_id:
            result = self.client.table("cleansing_recipe_history")\
                .select("*")\
                .eq("recipe_id", recipe_id)\
                .order("executed_at", desc=True)\
                .limit(limit)\
                .execute()
        else:
            # project_idからレシピID一覧を取得して履歴を取得
            recipes = self.get_recipes(project_id, active_only=False)
            recipe_ids = [r["id"] for r in recipes]
            if not recipe_ids:
                return []

            result = self.client.table("cleansing_recipe_history")\
                .select("*")\
                .in_("recipe_id", recipe_ids)\
                .order("executed_at", desc=True)\
                .limit(limit)\
                .execute()

        return result.data or []

    # ========== Drift Reports ==========

    def save_drift_report(
        self,
        project_id: str,
        current_dataset_id: str,
        reference_dataset_id: str,
        report: dict
    ) -> Optional[dict]:
        """ドリフトレポート保存"""
        data = {
            "project_id": project_id,
            "current_dataset_id": current_dataset_id,
            "reference_dataset_id": reference_dataset_id,
            "overall_drift_score": report.get("overall_score"),
            "column_reports": report.get("column_reports"),
            "new_labels": report.get("new_labels"),
            "missing_labels": report.get("missing_labels"),
            "distribution_changes": report.get("distribution_changes"),
            "alert_level": report.get("alert_level", "info"),
            "alerts": report.get("alerts"),
            "created_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_drift_reports").insert(data).execute()
        return result.data[0] if result.data else None

    def get_drift_reports(
        self,
        project_id: str,
        alert_level: str = None
    ) -> List[dict]:
        """ドリフトレポート一覧取得"""
        query = self.client.table("cleansing_drift_reports")\
            .select("*")\
            .eq("project_id", project_id)

        if alert_level:
            query = query.eq("alert_level", alert_level)

        result = query.order("created_at", desc=True).execute()
        return result.data or []

    def get_drift_report(self, report_id: str) -> Optional[dict]:
        """ドリフトレポート取得"""
        result = self.client.table("cleansing_drift_reports")\
            .select("*")\
            .eq("id", report_id)\
            .single()\
            .execute()
        return result.data

    # ========== Mappings ==========

    def save_mapping(
        self,
        project_id: str,
        name: str,
        column_name: str,
        mappings: dict
    ) -> Optional[dict]:
        """マッピング保存"""
        data = {
            "project_id": project_id,
            "name": name,
            "column_name": column_name,
            "mappings": mappings,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        result = self.client.table("cleansing_mappings").insert(data).execute()
        return result.data[0] if result.data else None

    def get_mappings(
        self,
        project_id: str,
        column_name: str = None
    ) -> List[dict]:
        """マッピング取得"""
        query = self.client.table("cleansing_mappings")\
            .select("*")\
            .eq("project_id", project_id)\
            .eq("is_active", True)

        if column_name:
            query = query.eq("column_name", column_name)

        result = query.execute()
        return result.data or []

    def delete_mapping(self, mapping_id: str) -> bool:
        """マッピング削除（非活性化）"""
        result = self.client.table("cleansing_mappings")\
            .update({"is_active": False})\
            .eq("id", mapping_id)\
            .execute()
        return bool(result.data)


def df_to_metadata(df: pd.DataFrame, file_name: str = None) -> dict:
    """DataFrameからデータセットメタデータを生成"""
    columns_info = []
    for col in df.columns:
        col_info = {
            "name": col,
            "dtype": str(df[col].dtype),
            "null_count": int(df[col].isnull().sum()),
            "null_percent": float(df[col].isnull().mean() * 100),
            "unique_count": int(df[col].nunique()),
            "sample_values": [str(v) for v in df[col].dropna().head(5).tolist()]
        }
        columns_info.append(col_info)

    # 統計量
    statistics = {
        "numeric": {},
        "categorical": {}
    }

    for col in df.select_dtypes(include=['number']).columns:
        statistics["numeric"][col] = {
            "mean": float(df[col].mean()) if not df[col].isnull().all() else None,
            "std": float(df[col].std()) if not df[col].isnull().all() else None,
            "min": float(df[col].min()) if not df[col].isnull().all() else None,
            "max": float(df[col].max()) if not df[col].isnull().all() else None
        }

    for col in df.select_dtypes(include=['object', 'category']).columns:
        value_counts = df[col].value_counts().head(20).to_dict()
        statistics["categorical"][col] = {str(k): v for k, v in value_counts.items()}

    return {
        "file_name": file_name,
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns_info": columns_info,
        "statistics": statistics
    }
