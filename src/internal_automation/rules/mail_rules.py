from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MailRuleSignals:
    is_auto_sender: bool
    is_promotional_like: bool
    is_scout_like: bool
    has_unsubscribe_marker: bool
    looks_like_scheduling_request: bool
    looks_like_cancel_request: bool
    looks_like_reschedule_request: bool
    is_noise_like: bool


_AUTO_SENDER_MARKERS = (
    "no-reply",
    "noreply",
    "do-not-reply",
    "donotreply",
    "mailer-daemon",
    "postmaster",
    "notification",
    "notifications",
)
_UNSUBSCRIBE_MARKERS = (
    "unsubscribe",
    "配信停止",
    "配信解除",
    "購読解除",
)
_PROMOTIONAL_MARKERS = (
    "newsletter",
    "メルマガ",
    "promotion",
    "promo",
    "キャンペーン",
    "広告",
    "セール",
    "special offer",
)
_SCOUT_MARKERS = (
    "scout",
    "スカウト",
    "求人",
    "採用",
    "recruit",
    "recruitment",
    "job offer",
    "ヘッドハンティング",
)
_SCHEDULING_MARKERS = (
    "日程",
    "候補日時",
    "打合せ",
    "打ち合わせ",
    "meeting",
    "schedule",
    "予約",
    "空き時間",
    "availability",
)
_CANCEL_MARKERS = (
    "キャンセル",
    "cancel",
    "取り消し",
    "取消",
    "中止",
)
_RESCHEDULE_MARKERS = (
    "リスケ",
    "reschedule",
    "日程変更",
    "時間変更",
    "再調整",
    "延期",
    "変更希望",
)


def build_mail_rule_signals(*, subject: str, from_address: str, body_text: str) -> MailRuleSignals:
    normalized_subject = _normalize(subject)
    normalized_from = _normalize(from_address)
    normalized_body = _normalize(body_text)
    merged_text = f"{normalized_subject}\n{normalized_body}"

    is_auto_sender = _contains_any(normalized_from, _AUTO_SENDER_MARKERS)
    has_unsubscribe_marker = _contains_any(merged_text, _UNSUBSCRIBE_MARKERS)
    is_promotional_like = _contains_any(merged_text, _PROMOTIONAL_MARKERS)
    is_scout_like = _contains_any(f"{normalized_from}\n{merged_text}", _SCOUT_MARKERS)
    looks_like_scheduling_request = _contains_any(merged_text, _SCHEDULING_MARKERS)
    looks_like_cancel_request = _contains_any(merged_text, _CANCEL_MARKERS)
    looks_like_reschedule_request = _contains_any(merged_text, _RESCHEDULE_MARKERS)

    is_noise_like = is_auto_sender or has_unsubscribe_marker or is_promotional_like or is_scout_like

    return MailRuleSignals(
        is_auto_sender=is_auto_sender,
        is_promotional_like=is_promotional_like,
        is_scout_like=is_scout_like,
        has_unsubscribe_marker=has_unsubscribe_marker,
        looks_like_scheduling_request=looks_like_scheduling_request,
        looks_like_cancel_request=looks_like_cancel_request,
        looks_like_reschedule_request=looks_like_reschedule_request,
        is_noise_like=is_noise_like,
    )


def _normalize(value: str) -> str:
    return value.strip().lower()


def _contains_any(text: str, markers: tuple[str, ...]) -> bool:
    return any(marker in text for marker in markers)
