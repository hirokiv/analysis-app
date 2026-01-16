"""
Supabase・セッション管理
"""
import streamlit as st
import json
import uuid
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv
from supabase import create_client, Client

from .constants import DEFAULT_MODELS, DEFAULT_CLASS_LABELS, DEFAULT_TARGET_NAME
from .preprocessing import serialize_model, deserialize_model, df_to_json, json_to_df

# 環境変数の読み込み
load_dotenv()


@st.cache_resource
def get_supabase_client() -> Client | None:
    """Supabaseクライアントを取得（キャッシュ）"""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_KEY")
    if url and key:
        try:
            return create_client(url, key)
        except Exception as e:
            st.warning(f"Supabase接続エラー: {e}")
            return None
    return None


def load_app_setting(key: str, default=None):
    """Supabaseからアプリ設定を読み込む"""
    supabase = get_supabase_client()
    if supabase is None:
        return default
    try:
        response = supabase.table("app_settings").select("value").eq("key", key).single().execute()
        if response.data:
            return response.data["value"]
    except Exception:
        pass
    return default


def save_app_setting(key: str, value, description: str = None):
    """Supabaseにアプリ設定を保存"""
    supabase = get_supabase_client()
    if supabase is None:
        return False
    try:
        data = {"key": key, "value": value}
        if description:
            data["description"] = description
        supabase.table("app_settings").upsert(data, on_conflict="key").execute()
        return True
    except Exception as e:
        st.warning(f"設定保存エラー: {e}")
        return False


def get_or_create_session_id() -> str:
    """セッションIDを取得または作成"""
    if "_supabase_session_id" not in st.session_state:
        st.session_state._supabase_session_id = str(uuid.uuid4())
    return st.session_state._supabase_session_id


def load_session_from_supabase() -> dict:
    """Supabaseからセッション状態を読み込む"""
    supabase = get_supabase_client()
    if supabase is None:
        return {}

    session_id = get_or_create_session_id()
    try:
        response = supabase.table("user_sessions").select("*").eq("session_id", session_id).single().execute()
        if response.data:
            result = {}
            # state_data からスカラー値を復元
            state_data = response.data.get("state_data", {})
            result.update(state_data)

            # DataFrameを復元
            if response.data.get("df_json"):
                result["df"] = json_to_df(response.data["df_json"])
            if response.data.get("df_original_json"):
                result["df_original"] = json_to_df(response.data["df_original_json"])

            # モデルを復元
            if response.data.get("model_binary"):
                result["model"] = deserialize_model(response.data["model_binary"])

            return result
    except Exception:
        pass
    return {}


def save_session_to_supabase():
    """セッション状態をSupabaseに保存"""
    supabase = get_supabase_client()
    if supabase is None:
        return False

    session_id = get_or_create_session_id()

    # スカラー値をstate_dataに集約
    state_data = {}
    scalar_keys = [
        "model_type", "task_type", "features_used", "target_name",
        "truncate_history", "binarize_threshold", "class_labels",
        "available_models", "train_result", "last_prediction"
    ]
    for key in scalar_keys:
        if key in st.session_state:
            value = st.session_state[key]
            # JSONシリアライズ可能な値のみ保存
            try:
                json.dumps(value)
                state_data[key] = value
            except (TypeError, ValueError):
                pass

    # データを準備
    data = {
        "session_id": session_id,
        "state_data": state_data,
        "expires_at": (datetime.now() + timedelta(hours=24)).isoformat()
    }

    # DataFrameをJSON化
    if "df" in st.session_state and st.session_state.df is not None:
        data["df_json"] = df_to_json(st.session_state.df)
    if "df_original" in st.session_state and st.session_state.df_original is not None:
        data["df_original_json"] = df_to_json(st.session_state.df_original)

    # モデルをシリアライズ
    if "model" in st.session_state and st.session_state.model is not None:
        model_str = serialize_model(st.session_state.model)
        if model_str:
            data["model_binary"] = model_str

    try:
        supabase.table("user_sessions").upsert(data, on_conflict="session_id").execute()
        return True
    except Exception as e:
        st.warning(f"セッション保存エラー: {e}")
        return False


def init_session_state():
    """セッション状態を初期化（Supabaseから読み込み）"""
    # 既に初期化済みの場合はスキップ
    if "_session_initialized" in st.session_state:
        return

    # Supabaseからセッションを読み込み
    saved_session = load_session_from_supabase()

    # デフォルト値の定義
    defaults = {
        "df": None,
        "df_original": None,
        "model": None,
        "model_type": "linear_regression",
        "task_type": "regression",
        "features_used": [],
        "target_name": load_app_setting("default_target_name", DEFAULT_TARGET_NAME),
        "truncate_history": [],
        "binarize_threshold": None,
        "class_labels": load_app_setting("class_labels", DEFAULT_CLASS_LABELS),
        "available_models": load_app_setting("available_models", None),
    }

    # Supabaseから読み込んだ値で上書き、なければデフォルト値を使用
    for key, default_value in defaults.items():
        if key in saved_session and saved_session[key] is not None:
            st.session_state[key] = saved_session[key]
        elif key not in st.session_state:
            st.session_state[key] = default_value

    # available_modelsがNoneの場合はDEFAULT_MODELSを使用
    if st.session_state.get("available_models") is None:
        st.session_state.available_models = DEFAULT_MODELS

    st.session_state._session_initialized = True
