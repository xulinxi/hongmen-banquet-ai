import os
import re

from streamlit.testing.v1 import AppTest


# UI tests must remain deterministic even when a developer's ignored .env selects OpenAI.
os.environ["LLM_PROVIDER"] = "offline"


def widget_by_label(widgets, label):
    matches = [widget for widget in widgets if widget.label == label]
    assert len(matches) == 1
    return matches[0]


def answer_act_one(app):
    widget_by_label(app.button, "Investigate the warning discreetly").click().run(timeout=20)
    widget_by_label(app.button, "Ask").click().run(timeout=20)
    return app


def complete_act_one(app):
    answer_act_one(app)
    widget_by_label(app.button, "ACCEPT & RESOLVE").click().run(timeout=20)
    return app


def test_app_loads_in_english_without_exceptions():
    app = AppTest.from_file("app.py").run(timeout=20)
    assert not app.exception
    assert app.title[0].value == "Hongmen Banquet AI Game Master"
    assert app.session_state["current_act"] == 1
    assert widget_by_label(app.button, "Act 2 · The Banquet").disabled
    assert not any(widget.label == "Ask the Game Master" for widget in app.text_input)
    visible_text = " ".join(item.value for item in app.markdown if item.value)
    assert 'class="scene-sigil"' in visible_text
    assert "act-art-night" in visible_text
    assert "设定你的故事" not in visible_text
    assert "20 / 39" not in visible_text
    assert "Compare Roles does not advance the story" in visible_text


def test_language_toggle_switches_interface_and_answer_to_chinese():
    app = AppTest.from_file("app.py").run(timeout=20)
    widget_by_label(app.radio, "Language / 语言").set_value("中文").run(timeout=20)
    assert not app.exception
    assert app.title[0].value == "鸿门宴 AI 剧本主持人"
    assert widget_by_label(app.selectbox, "玩家角色").options == ["刘邦", "项羽", "张良", "范增"]
    widget_by_label(app.button, "暗中核实警告").click().run(timeout=20)
    widget_by_label(app.text_input, "向主持人提问").set_value("今晚的警告因何而起？")
    widget_by_label(app.button, "提问").click().run(timeout=20)
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "剧本主持人" in rendered
    assert "宴席中的每个动作" in rendered
    assert "hm_024" not in rendered


def test_language_toggle_preserves_the_selected_answer_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    app = AppTest.from_file("app.py").run(timeout=20)
    widget_by_label(app.selectbox, "Answer provider").set_value("offline").run(timeout=20)

    widget_by_label(app.radio, "Language / 语言").set_value("中文").run(timeout=20)

    assert widget_by_label(app.selectbox, "回答方式").value == "offline"
    assert app.session_state["answer_provider"] == "offline"
    assert not app.exception


def test_english_warning_suggestion_retrieves_permitted_evidence():
    app = AppTest.from_file("app.py").run(timeout=20)
    widget_by_label(app.button, "Investigate the warning discreetly").click().run(timeout=20)
    widget_by_label(app.text_input, "Ask the Game Master").set_value(
        "What danger prompted the warning tonight?"
    )
    widget_by_label(app.button, "Ask").click().run(timeout=20)

    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "not yet have enough permitted information" not in rendered
    assert "The room offers evidence" in rendered
    assert not app.exception


def test_answering_unlocks_and_advances_to_the_next_act():
    app = AppTest.from_file("app.py").run(timeout=20)
    answer_act_one(app)
    assert widget_by_label(app.button, "ACCEPT & RESOLVE")
    assert widget_by_label(app.button, "REVISE QUESTION")
    assert not any(widget.label in {"👍", "👎"} for widget in app.button)
    assert widget_by_label(app.button, "Act 2 · The Banquet").disabled
    widget_by_label(app.button, "ACCEPT & RESOLVE").click().run(timeout=20)
    assert not widget_by_label(app.button, "Act 2 · The Banquet").disabled
    assert not any(widget.label == "REVISE QUESTION" for widget in app.button)
    widget_by_label(app.button, "Continue to Act 2 →").click().run(timeout=20)
    assert not app.exception
    assert app.session_state["current_act"] == 2
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "Act 2 · The Banquet" in rendered
    assert "Entering Act 2 · The Banquet" in rendered
    assert "act-art-banquet" in rendered


def test_main_chapter_buttons_switch_acts_without_sidebar_controls():
    app = AppTest.from_file("app.py").run(timeout=20)
    complete_act_one(app)
    widget_by_label(app.button, "Act 2 · The Banquet").click().run(timeout=20)
    assert not app.exception
    assert app.session_state["current_act"] == 2
    assert not any(widget.label == "Current act" for widget in app.radio)


def test_compare_question_resets_to_chinese_when_language_changes():
    app = AppTest.from_file("app.py").run(timeout=20)
    english_question = widget_by_label(app.text_input, "Question for both roles")
    assert english_question.value == "Who is threatening me, and what can I know for certain?"
    widget_by_label(app.radio, "Language / 语言").set_value("中文").run(timeout=20)
    chinese_question = widget_by_label(app.text_input, "向两个角色提出的问题")
    assert chinese_question.value == "谁在威胁我？目前有哪些事可以确定？"


def test_action_changes_game_state_and_locks_the_act_choice():
    app = AppTest.from_file("app.py").run(timeout=20)
    widget_by_label(app.button, "Investigate the warning discreetly").click().run(timeout=20)
    assert not app.exception
    assert app.session_state["room_tension"] == 40
    assert app.session_state["player_influence"] == 53
    assert app.session_state["chosen_actions"][1] == "verify_warning"
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "The camp stays calm" in rendered
    assert not any(widget.label == "Alert your closest ally now" for widget in app.button)
    assert widget_by_label(app.text_input, "Ask the Game Master")


def test_changing_role_resets_decisions_and_uses_role_influence():
    app = AppTest.from_file("app.py").run(timeout=20)
    widget_by_label(app.button, "Alert your closest ally now").click().run(timeout=20)
    widget_by_label(app.selectbox, "Player role").set_value("Zhang Liang").run(timeout=20)
    assert app.session_state["room_tension"] == 45
    assert app.session_state["player_influence"] == 60
    assert app.session_state["action_history"] == []


def test_technical_settings_have_friendly_labels_and_explanations():
    app = AppTest.from_file("app.py").run(timeout=20)
    retrieval = widget_by_label(app.selectbox, "Retrieval method")
    narrator = widget_by_label(app.radio, "Narrator style")
    assert "Recommended · hybrid + story-aware reranking" in retrieval.options
    assert retrieval.value == "Recommended · hybrid + story-aware reranking"
    assert narrator.options == ["Immersive storyteller", "Brief clue report"]
    captions = " ".join(item.value for item in app.caption if item.value)
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "boosts clues whose titles" in captions
    assert "Hybrid + reranking + query expansion" in retrieval.options
    assert "up to 3 evidence items" in captions
    assert "OpenAI does not unlock hidden evidence" in rendered


def test_openai_provider_offers_session_only_password_field():
    app = AppTest.from_file("app.py").run(timeout=20)
    widget_by_label(app.selectbox, "Answer provider").set_value("openai").run(timeout=20)
    api_key = widget_by_label(app.text_input, "OpenAI API key")
    assert api_key.proto.type == api_key.proto.PASSWORD
    api_key.set_value("test-session-key").run(timeout=20)
    notices = " ".join(item.value for item in app.success if item.value)
    captions = " ".join(item.value for item in app.caption if item.value)
    assert "connection will be verified" in notices
    assert "ignored .env file" in captions
    assert not app.exception


def test_offline_answer_identifies_that_no_external_model_was_called():
    app = AppTest.from_file("app.py").run(timeout=20)
    answer_act_one(app)
    captions = " ".join(item.value for item in app.caption if item.value)
    assert "Offline narration · no external model call" in captions


def test_revise_reopens_the_question_and_does_not_unlock_the_next_act():
    app = AppTest.from_file("app.py").run(timeout=20)
    answer_act_one(app)
    widget_by_label(app.button, "REVISE QUESTION").click().run(timeout=20)
    assert widget_by_label(app.text_input, "Ask the Game Master")
    assert widget_by_label(app.button, "Act 2 · The Banquet").disabled
    info_text = " ".join(item.value for item in app.info if item.value)
    assert "previous answer was set aside" in info_text


def test_default_liu_bang_question_is_spoiler_safe():
    app = AppTest.from_file("app.py").run(timeout=20)
    complete_act_one(app)
    widget_by_label(app.button, "Continue to Act 2 →").click().run(timeout=20)
    widget_by_label(app.button, "Send a discreet signal across the table").click().run(timeout=20)
    widget_by_label(app.text_input, "Ask the Game Master").set_value(
        "Why is Xiang Zhuang performing a sword dance?"
    )
    widget_by_label(app.button, "Ask").click().run(timeout=20)
    assert not app.exception
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "Xiang Zhuang enters, toasts Xiang Yu" in rendered
    assert "Fan Zeng summons Xiang Zhuang and orders him" not in rendered
    assert "hm_024" not in rendered


def test_developer_diagnostics_can_reveal_ids_and_scores():
    app = AppTest.from_file("app.py").run(timeout=20)
    widget_by_label(app.checkbox, "Show developer diagnostics").set_value(True).run(timeout=20)
    widget_by_label(app.button, "Investigate the warning discreetly").click().run(timeout=20)
    widget_by_label(app.button, "Ask").click().run(timeout=20)
    rendered = " ".join(item.value for item in app.markdown if item.value)
    captions = " ".join(item.value for item in app.caption if item.value)
    assert re.search(r"hm_\d{3}", rendered)
    assert "score" in captions


def test_compare_roles_reveals_fan_zeng_private_context_only_on_his_side():
    app = AppTest.from_file("app.py").run(timeout=20)
    complete_act_one(app)
    widget_by_label(app.button, "Continue to Act 2 →").click().run(timeout=20)
    widget_by_label(app.button, "Compare answers").click().run(timeout=20)
    assert not app.exception
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "### Liu Bang" in rendered
    assert "### Fan Zeng" in rendered
    assert "Fan Zeng summons Xiang Zhuang and orders him" in rendered
    assert "hm_023" not in rendered


def test_risky_choice_changes_the_next_act_scene():
    app = AppTest.from_file("app.py").run(timeout=20)
    widget_by_label(app.button, "Alert your closest ally now").click().run(timeout=20)
    widget_by_label(app.button, "Ask").click().run(timeout=20)
    widget_by_label(app.button, "ACCEPT & RESOLVE").click().run(timeout=20)
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "Alternate timeline" in rendered
    widget_by_label(app.button, "Continue to Act 2 →").click().run(timeout=20)
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "hurried preparations were noticed" in rendered


def test_waiting_in_act_three_can_create_fatal_alternate_ending():
    app = AppTest.from_file("app.py").run(timeout=20)
    complete_act_one(app)
    widget_by_label(app.button, "Continue to Act 2 →").click().run(timeout=20)
    widget_by_label(app.button, "Send a discreet signal across the table").click().run(timeout=20)
    widget_by_label(app.button, "Ask").click().run(timeout=20)
    widget_by_label(app.button, "ACCEPT & RESOLVE").click().run(timeout=20)
    widget_by_label(app.button, "Continue to Act 3 →").click().run(timeout=20)
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "act-art-sword" in rendered
    widget_by_label(app.button, "Wait for a clearer opening").click().run(timeout=20)
    widget_by_label(app.button, "Ask").click().run(timeout=20)
    widget_by_label(app.button, "ACCEPT & RESOLVE").click().run(timeout=20)
    rendered = " ".join(item.value for item in app.markdown if item.value)
    assert "The Founder Who Never Was" in rendered
    assert "Liu Bang dies at Hongmen" in rendered
