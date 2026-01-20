"""
Repository基底クラス
Supabaseとのデータアクセスを抽象化
"""
from abc import ABC, abstractmethod
from typing import TypeVar, Generic, Optional, Any
from supabase import Client

T = TypeVar('T')


class BaseRepository(ABC, Generic[T]):
    """リポジトリ基底クラス"""

    def __init__(self, client: Client):
        """
        Args:
            client: Supabaseクライアント
        """
        if client is None:
            raise ValueError("Supabase client is required")
        self._client = client

    @property
    def client(self) -> Client:
        return self._client

    @property
    @abstractmethod
    def table_name(self) -> str:
        """メインテーブル名"""
        pass

    @property
    @abstractmethod
    def bucket_name(self) -> str:
        """Storageバケット名"""
        pass

    @abstractmethod
    def save(self, data: T, **kwargs) -> str:
        """データを保存してIDを返す"""
        pass

    @abstractmethod
    def load(self, id: str) -> T:
        """IDからデータを読み込む"""
        pass

    @abstractmethod
    def list_all(self, **filters) -> list:
        """一覧を取得"""
        pass

    def delete(self, id: str) -> bool:
        """削除"""
        try:
            self.client.table(self.table_name).delete().eq("id", id).execute()
            return True
        except Exception:
            return False

    def exists(self, id: str) -> bool:
        """存在確認"""
        try:
            result = self.client.table(self.table_name)\
                .select("id").eq("id", id).single().execute()
            return result.data is not None
        except Exception:
            return False


class RepositoryError(Exception):
    """リポジトリ操作エラー"""
    pass


class NotFoundError(RepositoryError):
    """データが見つからないエラー"""
    pass


class StorageError(RepositoryError):
    """Storageアクセスエラー"""
    pass
