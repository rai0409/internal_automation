from __future__ import annotations

from typing import Any

from internal_automation.llm.base import LLMExecutor, OutputT
from internal_automation.tools.mail_tools import extract_first_iso_date


class FakeExecutor(LLMExecutor):
    def run_structured(
        self,
        *,
        crew_name: str,
        system_prompt: str,
        task_prompt: str,
        input_payload: dict[str, Any],
        output_model: type[OutputT],
    ) -> OutputT:
        del system_prompt, task_prompt

        if crew_name == "email_response":
            data = self._email_result(input_payload)
        elif crew_name == "meeting_summary":
            data = self._meeting_result(input_payload)
        elif crew_name == "daily_digest":
            data = self._digest_result(input_payload)
        else:
            raise ValueError(f"Unsupported fake crew: {crew_name}")

        return output_model.model_validate(data)

    def _email_result(self, payload: dict[str, Any]) -> dict[str, Any]:
        subject = str(payload.get("subject", ""))
        body = str(payload.get("body_text", ""))
        text = f"{subject}\n{body}".lower()

        category = "inquiry"
        urgency = "medium"
        suggested_calendar_check = False
        needs_human_review = False
        extracted_request_type = None

        if any(keyword in text for keyword in ["キャンセル", "変更", "reschedule", "cancel"]):
            category = "booking_change_cancel"
            suggested_calendar_check = True
            extracted_request_type = "booking_change_cancel"
        elif any(keyword in text for keyword in ["予約", "日程", "meeting", "打合せ"]):
            category = "booking_new"
            suggested_calendar_check = True
            extracted_request_type = "booking_new"
        elif any(keyword in text for keyword in ["請求", "契約", "invoice", "billing"]):
            category = "billing_contract"
            extracted_request_type = "billing_contract"
        elif any(keyword in text for keyword in ["障害", "至急", "緊急", "urgent"]):
            category = "urgent_issue"
            urgency = "high"
            extracted_request_type = "urgent_issue"
        elif any(keyword in text for keyword in ["販促", "広告", "promotion"]):
            category = "info_or_noise"
            urgency = "low"
            extracted_request_type = "info_or_noise"

        extracted_booking_date = extract_first_iso_date(f"{subject}\n{body}")
        if category in {"booking_new", "booking_change_cancel"} and not extracted_booking_date:
            needs_human_review = True

        from_address = str(payload.get("from_address", "unknown@example.com"))
        customer_name = from_address.split("@", 1)[0]

        if category == "booking_change_cancel":
            reply = (
                "ご連絡ありがとうございます。\n"
                "日程変更/キャンセルのご依頼を承りました。\n"
                "変更後のご希望日時があれば、YYYY-MM-DD 形式でご共有ください。\n"
                "要確認事項がある場合は追ってご連絡いたします。"
            )
        elif category == "booking_new":
            reply = (
                "お問い合わせありがとうございます。\n"
                "ご予約のご希望を承りました。\n"
                "候補日時を確認のうえ、折り返しご連絡いたします。\n"
                "差し支えなければご希望日時を YYYY-MM-DD 形式でお知らせください。"
            )
        elif category == "urgent_issue":
            reply = (
                "至急のご連絡ありがとうございます。\n"
                "状況を確認し、優先的に対応いたします。\n"
                "追加情報が必要な場合はすぐにご連絡します。"
            )
        else:
            reply = (
                "ご連絡ありがとうございます。\n"
                "内容を確認し、必要に応じて担当よりご連絡いたします。"
            )

        return {
            "category": category,
            "urgency": urgency,
            "reply_draft": reply,
            "confidence": 0.93 if not needs_human_review else 0.72,
            "needs_human_review": needs_human_review,
            "extracted_booking_date": extracted_booking_date,
            "extracted_customer_name": customer_name,
            "extracted_request_type": extracted_request_type,
            "suggested_calendar_check": suggested_calendar_check,
        }

    @staticmethod
    def _meeting_result(payload: dict[str, Any]) -> dict[str, Any]:
        title = str(payload.get("meeting_title", "会議"))
        participants = payload.get("participants", [])
        transcript = str(payload.get("transcript_text", ""))

        decisions: list[str] = []
        if "決定" in transcript:
            decisions.append("議事録内の決定事項を確認済み")

        action_items = [
            "担当者ごとに次回までのタスクを更新する",
            "未確定事項を要確認として管理する",
        ]

        return {
            "summary": f"{title} の要点を整理しました。参加者: {', '.join(participants)}",
            "decisions": decisions or ["要確認"],
            "action_items": action_items,
            "open_questions": ["未確定の仕様範囲を要確認"],
        }

    @staticmethod
    def _digest_result(payload: dict[str, Any]) -> dict[str, Any]:
        triaged_count = len(payload.get("triaged_emails", []))
        meetings_count = len(payload.get("meeting_summaries", []))
        changes_count = len(payload.get("booking_change_summaries", []))
        date = str(payload.get("date", ""))

        return {
            "top_highlights": [f"{date} はメール {triaged_count} 件、会議要約 {meetings_count} 件を処理"],
            "pending_items": ["要確認ステータスのメール対応"],
            "booking_changes": [f"予約変更/キャンセル {changes_count} 件"],
            "next_day_priorities": ["高優先度メールの一次対応を朝一で実施"],
        }
