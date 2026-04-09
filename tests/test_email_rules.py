from __future__ import annotations

from internal_automation.rules.mail_rules import build_mail_rule_signals


def test_rule_signals_detect_auto_sender_and_unsubscribe() -> None:
    signals = build_mail_rule_signals(
        subject="Monthly newsletter",
        from_address="no-reply@news.example.com",
        body_text="Click here to unsubscribe / 配信停止",
    )

    assert signals.is_auto_sender is True
    assert signals.has_unsubscribe_marker is True
    assert signals.is_promotional_like is True
    assert signals.is_noise_like is True


def test_rule_signals_detect_scout_like() -> None:
    signals = build_mail_rule_signals(
        subject="スカウトのご案内",
        from_address="hr@recruit.example.com",
        body_text="採用ポジションをご提案します。",
    )

    assert signals.is_scout_like is True
    assert signals.is_noise_like is True


def test_rule_signals_detect_scheduling_cancel_reschedule() -> None:
    signals = build_mail_rule_signals(
        subject="会議日程の変更希望",
        from_address="customer@example.com",
        body_text="来週の打合せをキャンセルして、別日程にリスケしたいです。",
    )

    assert signals.looks_like_scheduling_request is True
    assert signals.looks_like_cancel_request is True
    assert signals.looks_like_reschedule_request is True
