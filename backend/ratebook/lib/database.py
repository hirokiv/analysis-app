"""
Ratebook Database Operations - レートブックのDB操作
"""

from typing import Optional
from supabase import Client

from .pricing import Ratebook, RateFactor


class RatebookDB:
    """レートブックのDB操作クラス"""

    def __init__(self, supabase: Client):
        self.supabase = supabase

    def save_ratebook(self, ratebook: Ratebook) -> Optional[dict]:
        """レートブックを保存"""
        try:
            data = {
                "name": ratebook.name,
                "version": ratebook.version,
                "base_price": float(ratebook.base_price),  # 明示的にfloat変換
                "factors": [
                    {
                        "name": f.name,
                        "categories": list(f.categories),  # リストに変換
                        "rates": {str(k): float(v) for k, v in f.rates.items()},  # キーも文字列化
                    }
                    for f in ratebook.factors
                ],
                "rates": self._flatten_rates(ratebook),
            }

            response = self.supabase.table("ratebooks").insert(data).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            import traceback
            error_msg = str(e)
            # APIError の詳細を取得
            if hasattr(e, 'message'):
                error_msg = e.message
            if hasattr(e, 'details'):
                error_msg += f" - {e.details}"
            print(f"Error saving ratebook: {error_msg}")
            print(f"Data: {data}")
            print(traceback.format_exc())
            raise Exception(error_msg) from e

    def update_ratebook(self, ratebook_id: str, ratebook: Ratebook) -> Optional[dict]:
        """レートブックを更新"""
        try:
            data = {
                "name": ratebook.name,
                "version": ratebook.version + 1,
                "base_price": ratebook.base_price,
                "factors": [
                    {
                        "name": f.name,
                        "categories": f.categories,
                        "rates": f.rates,
                    }
                    for f in ratebook.factors
                ],
                "rates": self._flatten_rates(ratebook),
            }

            response = (
                self.supabase.table("ratebooks")
                .update(data)
                .eq("id", ratebook_id)
                .execute()
            )
            return response.data[0] if response.data else None
        except Exception as e:
            print(f"Error updating ratebook: {e}")
            return None

    def get_ratebook(self, ratebook_id: str) -> Optional[Ratebook]:
        """レートブックを取得"""
        try:
            response = (
                self.supabase.table("ratebooks")
                .select("*")
                .eq("id", ratebook_id)
                .single()
                .execute()
            )
            if response.data:
                return self._dict_to_ratebook(response.data)
            return None
        except Exception:
            return None

    def get_ratebooks(self, limit: int = 50) -> list[dict]:
        """レートブック一覧を取得"""
        try:
            response = (
                self.supabase.table("ratebooks")
                .select("id, name, version, base_price, created_at, updated_at")
                .order("updated_at", desc=True)
                .limit(limit)
                .execute()
            )
            return response.data or []
        except Exception:
            return []

    def delete_ratebook(self, ratebook_id: str) -> bool:
        """レートブックを削除"""
        try:
            self.supabase.table("ratebooks").delete().eq("id", ratebook_id).execute()
            return True
        except Exception:
            return False

    def save_optimization_run(
        self,
        ratebook_id: str,
        result: dict,
        constraints: dict = None,
        session_id: str = None,
    ) -> Optional[str]:
        """最適化結果を保存

        Returns
        -------
        Optional[str]
            保存されたレコードのID
        """
        try:
            data = {
                "ratebook_id": ratebook_id,
                "session_id": session_id,
                "constraints": constraints,
                "initial_rates": result.get("initial_rates"),
                "optimized_rates": result.get("optimized_rates"),
                "initial_margin": result.get("initial_margin"),
                "optimized_margin": result.get("optimized_margin"),
                "margin_improvement_pct": result.get("margin_improvement_pct"),
                "initial_volume": result.get("initial_volume"),
                "optimized_volume": result.get("optimized_volume"),
                "iterations": result.get("iterations"),
                "success": result.get("success", False),
                "message": result.get("message"),
            }

            response = self.supabase.table("optimization_runs").insert(data).execute()
            if response.data:
                return response.data[0].get("id")
            return None
        except Exception as e:
            print(f"Error saving optimization run: {e}")
            return None

    def get_optimization_runs(
        self,
        ratebook_id: str,
        limit: int = 20
    ) -> list[dict]:
        """最適化履歴を取得"""
        try:
            response = (
                self.supabase.table("optimization_runs")
                .select("*")
                .eq("ratebook_id", ratebook_id)
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return response.data or []
        except Exception:
            return []

    def _flatten_rates(self, ratebook: Ratebook) -> dict:
        """レート係数をフラット化"""
        rates = {}
        for factor in ratebook.factors:
            for cat, rate in factor.rates.items():
                rates[f"{factor.name}_{cat}"] = float(rate)  # numpy型対策
        return rates

    def _dict_to_ratebook(self, data: dict) -> Ratebook:
        """辞書からRatebookを作成"""
        ratebook = Ratebook(
            name=data["name"],
            base_price=float(data["base_price"]),
            version=data.get("version", 1),
        )

        for f_data in data.get("factors", []):
            factor = RateFactor(
                name=f_data["name"],
                categories=f_data["categories"],
                rates=f_data["rates"],
            )
            ratebook.add_factor(factor)

        return ratebook
