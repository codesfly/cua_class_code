from w9_loop_skeleton import run_loop


def test_offline_loop_finishes_without_api_key():
    log = run_loop("在搜索框输入课程", max_steps=5)

    assert [item["action"] for item in log] == ["click", "type_text", "finish"]
    assert log[-1]["summary"] == "离线骨架演示完成"
