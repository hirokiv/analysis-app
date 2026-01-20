"""
モデル学習ページ: モデル選択・学習・評価
"""
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import matplotlib.pyplot as plt
import lightgbm as lgb
from sklearn.model_selection import train_test_split

from lib import (
    save_session_to_supabase,
    load_app_setting,
    save_app_setting,
)
from model_learning.lib import (
    create_model,
    train_model,
)


def render_training_page():
    """モデル学習ページをレンダリング"""
    st.header("モデル学習")

    if st.session_state.df is None:
        st.warning("⚠️ データタブでデータを読み込んでください")
        return

    df = st.session_state.df
    df_original = st.session_state.df_original
    target = st.session_state.target_name
    features = [col for col in df.columns if col != target]

    # Truncate状態の表示
    if len(df) != len(df_original):
        st.success(f"✅ **Truncate後のデータで学習**: {len(df)}行 (元: {len(df_original)}行)")
    else:
        st.info(f"📊 データ: {len(df)}行 (Truncateなし)")

    col1, col2 = st.columns([1, 1])

    with col1:
        selected_model_type, model_config, binarize_threshold, lgb_params, selected_features, test_size = \
            _render_training_settings(df, features, target)

    with col2:
        if "train_result" in st.session_state:
            _render_training_results()


def _render_training_settings(df: pd.DataFrame, features: list, target: str):
    """学習設定セクションをレンダリング"""
    st.subheader("学習設定")

    # モデル選択
    available_models = st.session_state.available_models
    model_options = list(available_models.keys())
    model_labels = [available_models[k]["name"] for k in model_options]
    selected_model_idx = st.selectbox(
        "モデルを選択",
        range(len(model_options)),
        format_func=lambda i: model_labels[i],
        key="model_selection"
    )
    selected_model_type = model_options[selected_model_idx]
    model_config = available_models[selected_model_type]
    st.caption(model_config["description"])

    # タスクタイプの判定
    task_type = model_config.get("task_type", "regression")
    binarize_threshold = None

    # 分類モデルの場合、二値化設定
    if task_type == "classification":
        binarize_threshold = _render_classification_settings(df, target)

    # LightGBMハイパーパラメータ
    lgb_params = {}
    if selected_model_type.startswith("lightgbm"):
        lgb_params = _render_lightgbm_params()

    # 特徴量選択
    selected_features = st.multiselect(
        "特徴量を選択",
        features,
        default=features[:3] if len(features) >= 3 else features
    )

    # 検証データ割合
    test_size = st.slider("検証データの割合", 0.1, 0.5, 0.2, 0.05)
    st.caption(f"訓練データ: {100 - int(test_size * 100)}% / 検証データ: {int(test_size * 100)}%")

    # 学習ボタン
    if st.button("🚀 モデルを学習", type="primary", disabled=len(selected_features) == 0):
        _execute_training(
            df, target, selected_features, selected_model_type, task_type,
            binarize_threshold, lgb_params, test_size
        )

    return selected_model_type, model_config, binarize_threshold, lgb_params, selected_features, test_size


def _render_classification_settings(df: pd.DataFrame, target: str) -> float:
    """分類モデルの設定をレンダリング"""
    st.markdown("---")
    st.subheader("🎯 目的変数の二値化")
    st.info("分類モデルは二値分類を行います。連続値の目的変数を二値化します。")

    binarize_method = st.radio(
        "二値化方法",
        ["中央値で分割", "閾値を指定"],
        horizontal=True,
        key="binarize_method"
    )

    default_threshold = float(df[target].median())

    if binarize_method == "中央値で分割":
        binarize_threshold = default_threshold
        st.write(f"中央値: **{binarize_threshold:.4f}**")
    else:
        binarize_threshold = st.number_input(
            "閾値を指定",
            value=default_threshold,
            min_value=float(df[target].min()),
            max_value=float(df[target].max()),
            key="binarize_threshold_input"
        )

    # クラス分布を表示
    y_binary = (df[target] >= binarize_threshold).astype(int)
    class_counts = y_binary.value_counts()

    class_labels = st.session_state.class_labels
    label_0 = class_labels.get("class_0", "クラス0")
    label_1 = class_labels.get("class_1", "クラス1")

    col_c1, col_c2 = st.columns(2)
    with col_c1:
        st.metric(f"{label_0} (< {binarize_threshold:.2f})", f"{class_counts.get(0, 0)}件")
    with col_c2:
        st.metric(f"{label_1} (≥ {binarize_threshold:.2f})", f"{class_counts.get(1, 0)}件")

    # クラスラベルのカスタマイズ
    _render_class_label_settings(binarize_threshold, label_0, label_1)

    st.markdown("---")

    return binarize_threshold


def _render_class_label_settings(binarize_threshold: float, label_0: str, label_1: str):
    """クラスラベル設定をレンダリング"""
    st.markdown("---")
    st.subheader("🏷️ クラスラベルの設定")

    current_target = load_app_setting("default_target_name", st.session_state.target_name)
    st.info(f"📊 現在の目的変数: **{current_target}**")
    st.caption("分類結果の表示に使用するラベル名を設定できます")

    col_l1, col_l2, col_save = st.columns([2, 2, 1])
    with col_l1:
        new_label_0 = st.text_input(
            "クラス0のラベル",
            value=label_0,
            key="label_0_input",
            help=f"閾値 {binarize_threshold:.2f} 未満のデータのラベル"
        )
    with col_l2:
        new_label_1 = st.text_input(
            "クラス1のラベル",
            value=label_1,
            key="label_1_input",
            help=f"閾値 {binarize_threshold:.2f} 以上のデータのラベル"
        )
    with col_save:
        st.write("")
        if st.button("💾 保存", key="save_labels"):
            new_labels = {"class_0": new_label_0, "class_1": new_label_1}
            st.session_state.class_labels = new_labels
            save_session_to_supabase()
            if save_app_setting("class_labels", new_labels, "ロジスティック回帰のクラスラベル"):
                st.success("✅ ラベルを保存しました")
            else:
                st.info("ℹ️ ラベルを更新しました（ローカル）")
            st.rerun()


def _render_lightgbm_params() -> dict:
    """LightGBMハイパーパラメータをレンダリング"""
    st.markdown("---")
    st.subheader("⚙️ LightGBM ハイパーパラメータ")

    lgb_params = {}

    with st.expander("📊 基本設定", expanded=True):
        lgb_col1, lgb_col2 = st.columns(2)
        with lgb_col1:
            lgb_params["n_estimators"] = st.slider(
                "n_estimators（木の数）", 10, 500, 100, 10,
                help="決定木の数。多いほど精度が上がるが過学習のリスクも増加"
            )
            lgb_params["learning_rate"] = st.slider(
                "learning_rate（学習率）", 0.01, 0.3, 0.1, 0.01, format="%.2f",
                help="各木の寄与度。小さいほど精度が上がるが学習が遅くなる"
            )
        with lgb_col2:
            lgb_params["num_leaves"] = st.slider(
                "num_leaves（葉の数）", 10, 100, 31, 1,
                help="各木の葉ノードの最大数。大きいほど複雑なパターンを学習"
            )
            lgb_params["max_depth"] = st.slider(
                "max_depth（木の深さ）", -1, 20, -1, 1,
                help="-1は無制限。制限すると過学習を抑制"
            )

    with st.expander("📐 正則化", expanded=False):
        reg_col1, reg_col2 = st.columns(2)
        with reg_col1:
            lgb_params["reg_alpha"] = st.slider(
                "reg_alpha（L1正則化）", 0.0, 10.0, 0.0, 0.1, format="%.1f",
                help="L1正則化。スパース性を促進"
            )
        with reg_col2:
            lgb_params["reg_lambda"] = st.slider(
                "reg_lambda（L2正則化）", 0.0, 10.0, 0.0, 0.1, format="%.1f",
                help="L2正則化。過学習を抑制"
            )

    with st.expander("📦 サンプリング", expanded=False):
        samp_col1, samp_col2 = st.columns(2)
        with samp_col1:
            lgb_params["subsample"] = st.slider(
                "subsample（行サンプリング）", 0.5, 1.0, 1.0, 0.05, format="%.2f",
                help="各木で使用するデータの割合"
            )
        with samp_col2:
            lgb_params["colsample_bytree"] = st.slider(
                "colsample_bytree（列サンプリング）", 0.5, 1.0, 1.0, 0.05, format="%.2f",
                help="各木で使用する特徴量の割合"
            )

    lgb_params["min_child_samples"] = 20
    lgb_params["verbose"] = -1

    st.markdown("---")

    return lgb_params


def _execute_training(df, target, selected_features, model_type, task_type,
                      binarize_threshold, lgb_params, test_size):
    """モデル学習を実行"""
    with st.spinner("学習中..."):
        X = df[selected_features].values
        y = df[target].values

        if task_type == "classification" and binarize_threshold is not None:
            y = (y >= binarize_threshold).astype(int)

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=42
        )

        model = create_model(model_type, lgb_params)
        result = train_model(
            model, X_train, y_train, X_test, y_test, model_type,
            selected_features, lgb_params, binarize_threshold
        )

        st.session_state.model = model
        st.session_state.model_type = model_type
        st.session_state.task_type = task_type
        st.session_state.features_used = selected_features
        st.session_state.binarize_threshold = binarize_threshold
        st.session_state.train_result = result

    save_session_to_supabase()
    st.success("✅ 学習完了！")


def _render_training_results():
    """学習結果をレンダリング"""
    result = st.session_state.train_result
    model_type = st.session_state.get("model_type", "linear_regression")
    result_task_type = result.get("task_type", "regression")

    st.subheader("学習結果")
    train_size = result.get('train_size', '?')
    test_size = result.get('test_size', '?')
    if train_size != '?' and test_size != '?':
        st.caption(f"訓練データ: {train_size}件 / 検証データ: {test_size}件")

    if result_task_type == "regression":
        _render_regression_metrics(result)
    else:
        _render_classification_metrics(result)

    # モデル数式の表示
    if result["coefficients"] is not None and result["intercept"] is not None:
        _render_model_equation(result, result_task_type)

    # 係数の表示
    if result["coefficients"] is not None:
        _render_coefficients(result)

    # LightGBM固有の表示
    if model_type.startswith("lightgbm") and st.session_state.model is not None:
        _render_feature_importance()
        _render_hyperparameters(result)
        _render_tree_visualization()

    # 分類タスクの可視化
    if result_task_type == "classification":
        _render_classification_visualizations(result)


def _render_regression_metrics(result: dict):
    """回帰メトリクスを表示"""
    st.markdown("**📊 評価指標**")
    metrics_df = pd.DataFrame({
        "指標": ["R² Score", "MSE", "MAE"],
        "訓練データ": [
            f"{result['train_r2']:.4f}",
            f"{result['train_mse']:.4f}",
            f"{result['train_mae']:.4f}"
        ],
        "検証データ": [
            f"{result['test_r2']:.4f}",
            f"{result['test_mse']:.4f}",
            f"{result['test_mae']:.4f}"
        ]
    })
    st.dataframe(metrics_df, use_container_width=True, hide_index=True)

    r2_diff = result['train_r2'] - result['test_r2']
    if r2_diff > 0.1:
        st.warning(f"⚠️ 過学習の可能性: 訓練R²と検証R²の差が {r2_diff:.4f} あります")
    elif result['test_r2'] > result['train_r2']:
        st.info("ℹ️ 検証データの方が良いスコアです（稀なケース）")


def _render_classification_metrics(result: dict):
    """分類メトリクスを表示"""
    st.markdown("**📊 評価指標**")
    metrics_df = pd.DataFrame({
        "指標": ["Accuracy", "Precision", "Recall", "F1 Score", "ROC-AUC"],
        "訓練データ": [
            f"{result['train_accuracy']:.4f}",
            f"{result['train_precision']:.4f}",
            f"{result['train_recall']:.4f}",
            f"{result['train_f1']:.4f}",
            f"{result['train_roc_auc']:.4f}" if result.get('train_roc_auc') else "N/A"
        ],
        "検証データ": [
            f"{result['test_accuracy']:.4f}",
            f"{result['test_precision']:.4f}",
            f"{result['test_recall']:.4f}",
            f"{result['test_f1']:.4f}",
            f"{result['test_roc_auc']:.4f}" if result.get('test_roc_auc') else "N/A"
        ]
    })
    st.dataframe(metrics_df, use_container_width=True, hide_index=True)

    acc_diff = result['train_accuracy'] - result['test_accuracy']
    if acc_diff > 0.1:
        st.warning(f"⚠️ 過学習の可能性: 訓練Accuracyと検証Accuracyの差が {acc_diff:.4f} あります")


def _render_model_equation(result: dict, task_type: str):
    """モデル数式を表示"""
    st.subheader("📐 モデル数式")

    target_name = st.session_state.target_name
    intercept = result["intercept"]
    coefficients = result["coefficients"]

    if task_type == "regression":
        equation_parts = [f"{intercept:.4f}"]
        for feat, coef in coefficients.items():
            sign = "+" if coef >= 0 else "-"
            equation_parts.append(f"{sign} {abs(coef):.4f} \\times \\text{{{feat}}}")

        latex_equation = f"\\text{{{target_name}}} = " + " ".join(equation_parts)
        st.latex(latex_equation)
    else:
        st.write("**ロジット（対数オッズ）:**")
        equation_parts = [f"{intercept:.4f}"]
        for feat, coef in coefficients.items():
            sign = "+" if coef >= 0 else "-"
            equation_parts.append(f"{sign} {abs(coef):.4f} \\times \\text{{{feat}}}")

        logit_equation = "\\text{logit}(P) = " + " ".join(equation_parts)
        st.latex(logit_equation)

        st.write("**確率:**")
        st.latex(r"P(Y=1) = \frac{1}{1 + e^{-\text{logit}(P)}}")

    # コード形式
    with st.expander("📋 コードで使える形式"):
        if task_type == "regression":
            code_equation = f"{target_name} = {intercept:.6f}"
            for feat, coef in coefficients.items():
                sign = "+" if coef >= 0 else "-"
                code_equation += f" {sign} {abs(coef):.6f} * {feat}"
            st.code(code_equation, language="python")

            python_func = f"def predict_{target_name.lower()}("
            python_func += ", ".join(coefficients.keys()) + "):\n"
            python_func += f"    return {intercept:.6f}"
            for feat, coef in coefficients.items():
                sign = "+" if coef >= 0 else "-"
                python_func += f" {sign} {abs(coef):.6f} * {feat}"
            st.code(python_func, language="python")
        else:
            python_func = "import numpy as np\n\n"
            python_func += f"def predict_probability("
            python_func += ", ".join(coefficients.keys()) + "):\n"
            python_func += f"    logit = {intercept:.6f}"
            for feat, coef in coefficients.items():
                sign = "+" if coef >= 0 else "-"
                python_func += f" {sign} {abs(coef):.6f} * {feat}"
            python_func += "\n    return 1 / (1 + np.exp(-logit))"
            st.code(python_func, language="python")


def _render_coefficients(result: dict):
    """係数を表示"""
    st.subheader("係数")
    coef_df = pd.DataFrame({
        "特徴量": list(result["coefficients"].keys()),
        "係数": list(result["coefficients"].values())
    })
    coef_df = coef_df.sort_values("係数", key=abs, ascending=False)
    st.dataframe(coef_df, use_container_width=True, hide_index=True)
    st.caption(f"切片: {result['intercept']:.4f}")


def _render_feature_importance():
    """特徴量重要度を表示"""
    st.subheader("📊 特徴量重要度")

    imp_col1, imp_col2 = st.columns([1, 2])
    with imp_col1:
        importance_type = st.radio(
            "重要度タイプ",
            ["gain", "split"],
            horizontal=True,
            key="importance_type",
            help="gain: 情報利得の合計（推奨） / split: 分岐に使用された回数"
        )

    try:
        lgb_model = st.session_state.model
        importance_values = lgb_model.booster_.feature_importance(importance_type=importance_type)
        feature_names = st.session_state.features_used

        importance_df = pd.DataFrame({
            "特徴量": feature_names,
            "重要度": importance_values
        })
        importance_df = importance_df.sort_values("重要度", ascending=True)

        total = importance_df["重要度"].sum()
        if total > 0:
            importance_df["重要度（正規化）"] = importance_df["重要度"] / total

        with imp_col2:
            if importance_type == "split":
                st.caption("📌 **split**: 各特徴量が分岐に使われた回数。高カーディナリティ変数が高くなりやすい。")
            else:
                st.caption("📌 **gain**: 各特徴量による情報利得の合計。予測精度への貢献度をより正確に反映。")

        fig = px.bar(
            importance_df,
            x="重要度",
            y="特徴量",
            orientation='h',
            color="重要度",
            color_continuous_scale="Blues"
        )
        fig.update_layout(
            height=max(300, len(importance_df) * 40),
            showlegend=False,
            coloraxis_showscale=False,
            title=f"特徴量重要度 ({importance_type})"
        )
        st.plotly_chart(fig, use_container_width=True)

        with st.expander("📋 重要度の詳細データ"):
            display_df = importance_df.sort_values("重要度", ascending=False)
            if "重要度（正規化）" in display_df.columns:
                display_df["重要度（%）"] = (display_df["重要度（正規化）"] * 100).round(2)
                st.dataframe(
                    display_df[["特徴量", "重要度", "重要度（%）"]],
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.dataframe(
                    display_df[["特徴量", "重要度"]],
                    use_container_width=True,
                    hide_index=True
                )
    except Exception as e:
        st.warning(f"特徴量重要度の取得に失敗: {e}")


def _render_hyperparameters(result: dict):
    """ハイパーパラメータを表示"""
    if result.get("hyperparameters") is not None:
        with st.expander("⚙️ 使用したハイパーパラメータ"):
            hp = result["hyperparameters"]
            hp_col1, hp_col2 = st.columns(2)
            with hp_col1:
                st.write(f"**n_estimators**: {hp.get('n_estimators', 'N/A')}")
                st.write(f"**learning_rate**: {hp.get('learning_rate', 'N/A')}")
                st.write(f"**num_leaves**: {hp.get('num_leaves', 'N/A')}")
                st.write(f"**max_depth**: {hp.get('max_depth', 'N/A')}")
            with hp_col2:
                st.write(f"**reg_alpha**: {hp.get('reg_alpha', 'N/A')}")
                st.write(f"**reg_lambda**: {hp.get('reg_lambda', 'N/A')}")
                st.write(f"**subsample**: {hp.get('subsample', 'N/A')}")
                st.write(f"**colsample_bytree**: {hp.get('colsample_bytree', 'N/A')}")


def _render_tree_visualization():
    """決定木の可視化"""
    with st.expander("🌳 決定木の可視化"):
        st.caption("LightGBMのアンサンブル内の個別の決定木を表示します")

        n_trees = st.session_state.model.n_estimators_
        tree_idx = st.slider(
            "表示する木のインデックス",
            min_value=0,
            max_value=min(n_trees - 1, 99),
            value=0,
            help=f"全{n_trees}本の木のうち、表示する木を選択"
        )

        try:
            fig, ax = plt.subplots(figsize=(20, 12))
            lgb.plot_tree(
                st.session_state.model,
                tree_index=tree_idx,
                ax=ax,
                show_info=['split_gain', 'internal_value', 'leaf_count']
            )
            ax.set_title(f"決定木 #{tree_idx}", fontsize=14)
            st.pyplot(fig)
            plt.close(fig)

            st.caption(f"💡 この図は{n_trees}本の決定木のうち、{tree_idx}番目の木の構造を示しています")
        except Exception as e:
            st.warning(f"木の描画に失敗しました: {e}")
            st.info("graphvizがインストールされていない可能性があります。`graphviz`のインストールを実行してください。")


def _render_classification_visualizations(result: dict):
    """分類タスクの可視化"""
    cl = st.session_state.class_labels
    lbl_0 = cl.get("class_0", "クラス0")
    lbl_1 = cl.get("class_1", "クラス1")
    cm_labels = [lbl_0, lbl_1]

    # 混同行列
    st.subheader("混同行列")

    cm_data_option = st.radio(
        "表示するデータ",
        ["両方", "訓練データのみ", "検証データのみ"],
        horizontal=True,
        key="cm_data_option"
    )

    if cm_data_option == "両方":
        cm_col1, cm_col2 = st.columns(2)
        with cm_col1:
            st.caption("**訓練データ**")
            _render_confusion_matrix(result["train_confusion_matrix"], cm_labels, "Blues")

        with cm_col2:
            st.caption("**検証データ**")
            _render_confusion_matrix(result["test_confusion_matrix"], cm_labels, "Greens")
    elif cm_data_option == "訓練データのみ":
        st.caption("**訓練データ**")
        _render_confusion_matrix(result["train_confusion_matrix"], cm_labels, "Blues", height=350)
    else:
        st.caption("**検証データ**")
        _render_confusion_matrix(result["test_confusion_matrix"], cm_labels, "Greens", height=350)

    # ROC曲線
    if result.get("fpr") is not None and result.get("tpr") is not None:
        st.subheader("ROC曲線（検証データ）")
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=result["fpr"],
            y=result["tpr"],
            mode="lines",
            name=f"ROC (AUC = {result['test_roc_auc']:.4f})",
            line=dict(color="#3b82f6", width=2)
        ))
        fig.add_trace(go.Scatter(
            x=[0, 1],
            y=[0, 1],
            mode="lines",
            name="ランダム",
            line=dict(dash="dash", color="gray")
        ))
        fig.update_layout(
            xaxis_title="False Positive Rate",
            yaxis_title="True Positive Rate",
            height=400
        )
        st.plotly_chart(fig, use_container_width=True)


def _render_confusion_matrix(cm, labels: list, color_scale: str, height: int = 300):
    """混同行列を表示"""
    fig = px.imshow(
        cm,
        labels=dict(x="予測", y="実測", color="件数"),
        x=labels,
        y=labels,
        text_auto=True,
        color_continuous_scale=color_scale
    )
    fig.update_layout(height=height)
    st.plotly_chart(fig, use_container_width=True)
