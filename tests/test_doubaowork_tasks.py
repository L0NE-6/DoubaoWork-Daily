import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import doubaowork_daily as wb


class TaskClient:
    """Minimal fake DoubaoClient covering task-center endpoints."""

    def __init__(self, details):
        self.details = list(details)
        self.calls = []
        self.account = wb.Account("账号", "sessionid=x", {"sessionid": "x"})
        self.last_diagnostic = {}

    def set_checked_in_today(self, checked):
        self.last_diagnostic["checked_in_today"] = checked

    def post(self, path, body, timeout=30.0):
        self.calls.append((path, body))
        if path == "/alice/user/launch":
            return {"code": 0, "data": {"ug_campaign_info": {"campaign_group_code": wb.V3_GROUP}}}
        if path in ("/alice/ug/campaign/v3/detail/", "/alice/ug/campaign/list/"):
            if len(self.details) > 1:
                return self.details.pop(0)
            return self.details[0]
        if path == wb.EVENT_REPORT_PATH:
            return {"code": 0, "data": {"task_status": 2, "task_id": "inst-work-1"}}
        if path == wb.ITEM_REWARD_CLAIM_PATH:
            return {"code": 0, "data": {"task_status": 3}}
        raise AssertionError("unexpected path %s" % path)


def detail_with_tasks(rewarded=False, work_reported=False):
    state = 3 if rewarded else 2
    work_state = 3 if rewarded else (2 if work_reported else 1)
    return {
        "code": 0,
        "data": {
            "campaign_code": wb.V3_GROUP,
            "tasks": [
                {
                    "campaign_code": "daily-checkin",
                    "campaign_group_code": wb.V3_GROUP,
                    "task_status": 3,
                    "daily_checkin": {"checked_in_today": True},
                },
                {
                    "campaign_code": "pc_task_complete_work_task_daily",
                    "campaign_group_code": wb.V3_GROUP,
                    "title": "每日工作",
                    "task_status": state,
                    "task_id": "inst-work-1",
                    "task_kind": "work_task",
                },
                {
                    "campaign_code": "pc_growth_default_open_task",
                    "campaign_group_code": wb.V3_GROUP,
                    "title": "设置默认打开方式",
                    "task_status": work_state,
                    "reward_mode": 2,
                    "campaign_type": "select_work_fields",
                    "campaign_task_data": {
                        "work_field_selection": {
                            "multi_select": True,
                            "min_selected": 1,
                            "options": [
                                {"id": "office", "label": "办公"},
                                {"id": "code", "label": "代码"},
                            ],
                            "selected_ids": [],
                        }
                    },
                },
                {
                    "campaign_code": "xpert_entry",
                    "campaign_group_code": wb.V3_GROUP,
                    "title": "体验专家",
                    "task_status": 1,
                    "task_kind": "schema_jump",
                    "campaign_type": "schema_jump",
                },
            ],
            "new_user_reward": {
                "campaign_code": "new_user_gift",
                "campaign_group_code": wb.V3_GROUP,
                "title": "新人礼",
                "task_status": state,
                "task_id": "inst-new-1",
            },
            "milestones": [
                {
                    "campaign_code": "points_50",
                    "campaign_group_code": wb.V3_GROUP,
                    "title": "50 积分",
                    "task_status": state,
                    "task_kind": "points_milestone",
                    "milestone_threshold": 50,
                }
            ],
        },
    }


class CampaignTaskTests(unittest.TestCase):
    def test_summarize_is_read_only_and_lists_tasks(self):
        client = TaskClient([detail_with_tasks()])
        summary = wb.summarize_campaign_tasks(client)
        self.assertTrue(summary["ok"])
        self.assertEqual(6, summary["tasks_total"])
        self.assertEqual(1, summary["daily_tasks"])
        self.assertTrue(summary["has_invite"] is False)
        self.assertEqual([], [path for path, _ in client.calls if path != "/alice/user/launch" and path != "/alice/ug/campaign/v3/detail/"])

    def test_work_fields_report_then_claim_and_confirm(self):
        client = TaskClient([
            detail_with_tasks(False, work_reported=False),
            detail_with_tasks(False, work_reported=True),
            detail_with_tasks(True, work_reported=True),
        ])
        result = wb.run_campaign_tasks(client)
        self.assertTrue(result["ok"])
        self.assertEqual("claimed", result["status"])
        self.assertEqual(["pc_growth_default_open_task"], result["work_fields_reported"])
        event = [body for path, body in client.calls if path == wb.EVENT_REPORT_PATH]
        self.assertEqual(1, len(event))
        self.assertEqual("pc_growth_default_open_task", event[0]["campaign_item_code"])
        self.assertEqual("client_action", event[0]["scene"])
        self.assertIn("office", event[0]["params"]["work_field_ids"])

        claim_bodies = [body for path, body in client.calls if path == wb.ITEM_REWARD_CLAIM_PATH]
        codes = {body.get("campaign_item_code") or body.get("task_id") for body in claim_bodies}
        # 每日工作实例任务：三字段齐全；直接领奖/里程碑：只带活动与 item 编码；新人礼：task_id
        self.assertTrue(any(body.get("task_id") == "inst-work-1" and body.get("campaign_item_code") == "pc_task_complete_work_task_daily" for body in claim_bodies))
        self.assertTrue(any(body.get("campaign_item_code") == "pc_growth_default_open_task" and body.get("task_id") == "" for body in claim_bodies))
        self.assertTrue(any(body.get("campaign_item_code") == "points_50" and body.get("task_id") == "" for body in claim_bodies))
        self.assertTrue(any(body.get("task_id") == "inst-new-1" for body in claim_bodies))
        self.assertNotIn("xpert_entry", codes)
        self.assertEqual(set(result["claimed"]), set(result["confirmed"]))
        self.assertEqual([], result["failed"])

    def test_dry_run_never_posts_write_requests(self):
        client = TaskClient([detail_with_tasks(False)])
        result = wb.run_campaign_tasks(client, dry_run=True)
        self.assertTrue(result["ok"])
        self.assertEqual([], result["claimed"])
        self.assertFalse(any(path in (wb.EVENT_REPORT_PATH, wb.ITEM_REWARD_CLAIM_PATH) for path, _ in client.calls))

    def test_claim_failure_is_reported_not_raised(self):
        class FailingClient(TaskClient):
            def post(self, path, body, timeout=30.0):
                if path == wb.ITEM_REWARD_CLAIM_PATH:
                    return {"code": 0, "data": {"biz_error": {"code": 7, "message": "任务未完成"}}}
                return super().post(path, body, timeout)

        client = FailingClient([detail_with_tasks(False)])
        result = wb.run_campaign_tasks(client)
        self.assertTrue(result["ok"])
        self.assertEqual([], result["claimed"])
        self.assertTrue(any("任务未完成" in item["message"] for item in result["failed"]))


if __name__ == "__main__":
    unittest.main()
