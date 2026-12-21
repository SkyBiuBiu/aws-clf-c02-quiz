# -*- coding: utf-8 -*-
"""覆盖 21 个 API 的核心行为：读接口、单题提交/判分、组卷/交卷、错题本、记录、统计、设备隔离。"""
import pytest


# ---------- 只读/元数据接口 ----------

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_meta(client):
    d = client.get("/api/meta").json()
    assert d["total"] == 719
    assert d["single"] + d["multi"] == 719
    assert set(d["domains"]) == {"D1", "D2", "D3", "D4"}


def test_domains(client):
    d = client.get("/api/domains").json()
    assert [x["code"] for x in d] == ["D1", "D2", "D3", "D4"]
    assert sum(x["count"] for x in d) == 719


def test_questions_pagination(client):
    d = client.get("/api/questions", params={"page": 1, "size": 10}).json()
    assert d["total"] == 719
    assert d["size"] == 10
    assert len(d["items"]) == 10


def test_questions_keyword(client):
    d = client.get("/api/questions", params={"keyword": "S3", "size": 200}).json()
    assert d["total"] > 0
    assert d["total"] < 719


def test_questions_domain_filter(client):
    d = client.get("/api/questions", params={"domain": "D1", "size": 200}).json()
    assert d["total"] > 0
    assert all(x["domain"] == "D1" for x in d["items"])


def test_question_detail_no_answer(client):
    d = client.get("/api/questions/1").json()
    assert d["seq"] == 1
    assert "answer" not in d and "correct_answer" not in d
    assert "explain" not in d
    assert len(d["options"]) >= 2


def test_question_detail_not_found(client):
    assert client.get("/api/questions/999999").status_code == 404


# ---------- 单题提交 / 判分 ----------

def test_submit_correct(client, device):
    r = client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "C", "mode": "practice"})
    assert r.status_code == 200
    d = r.json()
    assert d["correct"] is True
    assert d["correct_answer"] == "C"
    assert "explain" in d


def test_submit_wrong(client, device):
    r = client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "A", "mode": "practice"})
    assert r.json()["correct"] is False


def test_submit_normalizes_multi(client, device):
    r = client.post("/api/submit", json={"device_id": device, "seq": 633, "answer": "A, C", "mode": "practice"})
    assert r.json()["user_answer"] == "AC"


def test_check_no_persist(client, device):
    r = client.post("/api/check", json={"device_id": device, "seq": 1, "answer": "C"})
    assert r.json()["correct"] is True
    # check 不落库
    rec = client.get("/api/records", params={"device_id": device}).json()
    assert rec["total"] == 0


def test_check_empty(client, device):
    d = client.post("/api/check", json={"device_id": device, "seq": 1, "answer": ""}).json()
    assert d["empty"] is True
    assert d["correct"] is False


# ---------- 组卷 / 交卷 ----------

def test_exam_create_exam_no_answer(client, device):
    r = client.post("/api/exam/create", json={"device_id": device, "count": 5, "mode": "exam", "order": "seq"})
    assert r.status_code == 200
    d = r.json()
    assert d["total"] == 5
    assert d["mode"] == "exam"
    assert "answer" not in d["questions"][0]
    assert "correct_answer" not in d["questions"][0]


def test_exam_create_recite_has_answer(client, device):
    d = client.post("/api/exam/create", json={"device_id": device, "count": 5, "mode": "recite"}).json()
    assert d["mode"] == "recite"
    q = d["questions"][0]
    assert "correct_answer" in q and "explain" in q
    assert d["limit_min"] is None  # 背题不限时


def test_exam_create_practice_has_answer(client, device):
    """练习模式随卷下发答案与解析，前端作答后可本地即时判分（无网络往返）"""
    d = client.post("/api/exam/create", json={"device_id": device, "count": 5, "mode": "practice", "order": "seq"}).json()
    assert d["mode"] == "practice"
    for q in d["questions"]:
        assert "correct_answer" in q and "explain" in q
        assert q["correct_answer"] and set(q["correct_answer"]) <= set("ABCDE")


def test_exam_paper_practice_has_answer_and_exam_not(client, device):
    p = client.post("/api/exam/create", json={"device_id": device, "count": 3, "mode": "practice"}).json()
    paper = client.get(f"/api/exam/{p['exam_id']}/paper", params={"device_id": device}).json()
    assert all("correct_answer" in q and "explain" in q for q in paper["questions"])
    e = client.post("/api/exam/create", json={"device_id": device, "count": 3, "mode": "exam"}).json()
    epaper = client.get(f"/api/exam/{e['exam_id']}/paper", params={"device_id": device}).json()
    assert all("correct_answer" not in q and "explain" not in q for q in epaper["questions"])


def test_exam_paper_restore(client, device):
    d = client.post("/api/exam/create", json={"device_id": device, "count": 3, "mode": "exam"}).json()
    eid = d["exam_id"]
    paper = client.get(f"/api/exam/{eid}/paper", params={"device_id": device})
    assert paper.status_code == 200
    assert paper.json()["total"] == 3


def test_exam_paper_device_mismatch(client, device):
    d = client.post("/api/exam/create", json={"device_id": device, "count": 3, "mode": "exam"}).json()
    assert client.get(f"/api/exam/{d['exam_id']}/paper", params={"device_id": "other-device"}).status_code == 403


def test_exam_submit_scoring(client, device):
    d = client.post("/api/exam/create", json={"device_id": device, "count": 3, "mode": "exam", "order": "seq"}).json()
    answers = [{"seq": q["seq"], "answer": "C"} for q in d["questions"]]  # 第1题答案为C
    r = client.post("/api/exam/submit", json={"exam_id": d["exam_id"], "device_id": device, "answers": answers})
    assert r.status_code == 200
    res = r.json()
    assert res["total"] == 3
    assert 0 <= res["correct"] <= 3
    assert res["rate"] == round(res["correct"] / 3 * 100, 1)
    assert len(res["results"]) == 3


def test_exam_submit_recite_rejected(client, device):
    d = client.post("/api/exam/create", json={"device_id": device, "count": 2, "mode": "recite"}).json()
    r = client.post("/api/exam/submit", json={"exam_id": d["exam_id"], "device_id": device, "answers": []})
    assert r.status_code == 400


def test_exams_list_excludes_recite(client, device):
    client.post("/api/exam/create", json={"device_id": device, "count": 2, "mode": "recite"})
    d = client.post("/api/exam/create", json={"device_id": device, "count": 2, "mode": "exam"}).json()
    client.post("/api/exam/submit", json={"exam_id": d["exam_id"], "device_id": device,
                                          "answers": [{"seq": q["seq"], "answer": ""} for q in d["questions"]]})
    items = client.get("/api/exams", params={"device_id": device}).json()["items"]
    assert all(x["mode"] != "recite" for x in items)
    assert len(items) == 1


def test_exam_detail_and_delete(client, device):
    d = client.post("/api/exam/create", json={"device_id": device, "count": 2, "mode": "exam"}).json()
    eid = d["exam_id"]
    client.post("/api/exam/submit", json={"exam_id": eid, "device_id": device,
                                          "answers": [{"seq": q["seq"], "answer": "A"} for q in d["questions"]]})
    detail = client.get(f"/api/exams/{eid}", params={"device_id": device})
    assert detail.status_code == 200
    assert len(detail.json()["items"]) == 2
    dele = client.delete(f"/api/exams/{eid}", params={"device_id": device})
    assert dele.json()["ok"] is True
    assert client.get(f"/api/exams/{eid}", params={"device_id": device}).status_code == 404


def test_exam_delete_device_mismatch(client, device):
    d = client.post("/api/exam/create", json={"device_id": device, "count": 2, "mode": "exam"}).json()
    assert client.delete(f"/api/exams/{d['exam_id']}", params={"device_id": "other"}).status_code == 403


# ---------- 错题本 ----------

def test_wrong_flow(client, device):
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "A"})  # 答错
    w = client.get("/api/wrong", params={"device_id": device}).json()
    assert w["total"] == 1
    assert w["items"][0]["seq"] == 1
    # 标记掌握
    client.post("/api/wrong/master", json={"device_id": device, "seq": 1})
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 0
    # 撤销掌握
    client.post("/api/wrong/unmaster", json={"device_id": device, "seq": 1})
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 1


def test_wrong_clear_and_restore(client, device):
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "A"})
    cleared = client.post("/api/wrong/clear", json={"device_id": device}).json()
    assert cleared["cleared"] == 1
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 0
    restored = client.post("/api/wrong/restore", json={"device_id": device, "seqs": [1]}).json()
    assert restored["restored"] == 1
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 1


# ---------- 记录 / 统计 ----------

def test_records_filter_delete(client, device):
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "C"})
    client.post("/api/submit", json={"device_id": device, "seq": 2, "answer": "A"})
    rec = client.get("/api/records", params={"device_id": device, "result": "1"}).json()
    assert rec["total"] == 1
    ids = [x["id"] for x in rec["items"]]
    dele = client.post("/api/records/delete", json={"device_id": device, "ids": ids}).json()
    assert dele["deleted"] == 1


def test_records_clear_scope(client, device):
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "C", "mode": "practice"})
    d = client.post("/api/exam/create", json={"device_id": device, "count": 2, "mode": "exam"}).json()
    client.post("/api/exam/submit", json={"exam_id": d["exam_id"], "device_id": device,
                                          "answers": [{"seq": q["seq"], "answer": ""} for q in d["questions"]]})
    client.post("/api/records/clear", json={"device_id": device, "scope": "exam"})
    assert client.get("/api/records", params={"device_id": device, "mode": "exam"}).json()["total"] == 0
    assert client.get("/api/records", params={"device_id": device, "mode": "practice"}).json()["total"] == 1


def test_stats(client, device):
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "C"})
    s = client.get("/api/stats", params={"device_id": device}).json()
    assert s["total"] == 1 and s["correct"] == 1 and s["unique"] == 1
    assert s["rate"] == 100.0


# ---------- 设备隔离 ----------

def test_device_isolation(client, device):
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "C"})
    assert client.get("/api/stats", params={"device_id": device}).json()["total"] == 1
    # 另一台设备用独立客户端（独立 cookie）：名下无数据
    from fastapi.testclient import TestClient
    import main
    with TestClient(main.app) as other:
        other.post("/api/device/claim", json={"device_id": "another-device"})
        assert other.get("/api/stats", params={"device_id": "another-device"}).json()["total"] == 0
        # 用别人 device_id 请求 → 403（凭证不一致）
        assert other.get("/api/stats", params={"device_id": device}).status_code == 403


# ---------- 设备凭证 / 越权防护 ----------

def test_claim_requires_no_prior_cookie_and_is_httponly():
    from fastapi.testclient import TestClient
    import main
    with TestClient(main.app) as c:
        r = c.post("/api/device/claim", json={"device_id": "brand-new-device-1"})
        assert r.status_code == 200
        assert r.json()["device_id"] == "brand-new-device-1"
        sc = r.headers.get("set-cookie", "")
        assert "dq_device=" in sc and "httponly" in sc.lower() and "samesite=lax" in sc.lower()


def test_unauthenticated_api_rejected():
    from fastapi.testclient import TestClient
    import main
    with TestClient(main.app) as c:
        assert c.get("/api/stats", params={"device_id": "whatever-123"}).status_code == 401
        assert c.post("/api/submit", json={"device_id": "whatever-123", "seq": 1, "answer": "C"}).status_code == 401


def test_claim_generates_id_when_invalid():
    from fastapi.testclient import TestClient
    import main
    with TestClient(main.app) as c:
        r = c.post("/api/device/claim", json={"device_id": "x"})  # 太短非法
        did = r.json()["device_id"]
        assert did != "x" and len(did) >= 8


def test_public_endpoints_need_no_cookie():
    from fastapi.testclient import TestClient
    import main
    with TestClient(main.app) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/api/meta").status_code == 200
        assert c.get("/api/domains").status_code == 200


def test_tampered_cookie_rejected():
    from fastapi.testclient import TestClient
    import main
    with TestClient(main.app) as c:
        # 伪造签名
        c.cookies.set("dq_device", "test-device-001." + "0" * 32)
        assert c.get("/api/stats", params={"device_id": "test-device-001"}).status_code == 401


# ---------- health 深度检查 ----------

def test_health_deep_fields(client):
    d = client.get("/health").json()
    assert d["status"] == "ok"
    assert d["version"]
    assert d["database"] == "ok"
    assert d["questions"] == 719


# ---------- 连接池复用 ----------

def test_db_pool_reuse():
    import main
    with main._db() as c1:
        c1.execute("SELECT 1").fetchone()
    # 归还后应可复用（池非空），不会报错
    with main._db() as c2:
        assert c2.execute("SELECT 1").fetchone()[0] == 1


# ---------- 错题本联动修复（v1.0.22）----------

def test_wrong_reenters_after_mastered_when_wrong_again(client, device):
    """标记已掌握后再答错，应重新回到错题本（不再被 mastered 永久屏蔽）"""
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "A"})
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 1
    client.post("/api/wrong/master", json={"device_id": device, "seq": 1})
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 0
    # 再次答错 → 清除掌握标记并回流
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "B"})
    w = client.get("/api/wrong", params={"device_id": device}).json()
    assert w["total"] == 1 and w["items"][0]["seq"] == 1
    assert client.get("/api/stats", params={"device_id": device}).json()["wrong"] == 1


def test_unanswered_not_in_wrong_book(client, device):
    """整卷提交时未作答题只计 0 分，不写入 records / 不进入错题本"""
    d = client.post("/api/exam/create", json={
        "device_id": device, "seqs": [1, 2, 3], "mode": "practice", "scope": "错题重练"}).json()
    answers = [{"seq": q["seq"], "answer": ""} for q in d["questions"]]
    r = client.post("/api/exam/submit", json={
        "exam_id": d["exam_id"], "device_id": device, "answers": answers}).json()
    assert r["total"] == 3 and r["correct"] == 0
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 0
    assert client.get("/api/records", params={"device_id": device}).json()["total"] == 0


def test_exam_submit_only_answered_enter_wrong_book(client, device):
    """已答错进入错题本，未作答不进入"""
    d = client.post("/api/exam/create", json={
        "device_id": device, "seqs": [1, 2, 3], "mode": "practice", "scope": "错题重练"}).json()
    answers = [{"seq": 1, "answer": "B"}, {"seq": 2, "answer": ""}, {"seq": 3, "answer": ""}]
    client.post("/api/exam/submit", json={"exam_id": d["exam_id"], "device_id": device, "answers": answers})
    recs = client.get("/api/records", params={"device_id": device}).json()
    assert recs["total"] == 1 and recs["items"][0]["seq"] == 1
    wrong = client.get("/api/wrong", params={"device_id": device}).json()
    assert wrong["total"] == 1 and wrong["items"][0]["seq"] == 1


def test_mastered_list_and_unmaster(client, device):
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "A"})
    client.post("/api/wrong/master", json={"device_id": device, "seq": 1})
    m = client.get("/api/wrong/mastered", params={"device_id": device}).json()
    assert m["total"] == 1 and m["items"][0]["seq"] == 1
    assert m["items"][0]["correct_answer"] == "C"
    client.post("/api/wrong/unmaster", json={"device_id": device, "seq": 1})
    assert client.get("/api/wrong/mastered", params={"device_id": device}).json()["total"] == 0
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 1


def test_questions_status_mastered_consistent(client, device):
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "A"})
    q = client.get("/api/questions", params={"device_id": device, "status": "wrong", "size": 200}).json()
    assert any(x["seq"] == 1 for x in q["items"])
    client.post("/api/wrong/master", json={"device_id": device, "seq": 1})
    q = client.get("/api/questions", params={"device_id": device, "status": "wrong", "size": 200}).json()
    assert all(x["seq"] != 1 for x in q["items"])
    m = client.get("/api/questions", params={"device_id": device, "status": "mastered", "size": 200}).json()
    assert [x["seq"] for x in m["items"]] == [1]


# ---------- 分片下发 / 练习逐题落库（v1.0.22）----------

def test_exam_create_returns_first_chunk_only(client, device):
    """组卷不再整卷下发：create 只返回元数据 + seqs + 首片 20 题，其余分片按需获取"""
    d = client.post("/api/exam/create", json={
        "device_id": device, "count": 25, "mode": "practice", "order": "seq"}).json()
    assert d["total"] == 25 and len(d["seqs"]) == 25
    assert d["chunk_size"] == 20 and d["offset"] == 0
    assert len(d["questions"]) == 20
    assert all("correct_answer" in q and "explain" in q for q in d["questions"])
    chunk = client.get(f"/api/exam/{d['exam_id']}/questions",
                       params={"device_id": device, "offset": 20, "limit": 20}).json()
    assert chunk["offset"] == 20 and chunk["total"] == 25
    assert len(chunk["questions"]) == 5
    assert [q["seq"] for q in chunk["questions"]] == d["seqs"][20:]


def test_exam_chunk_exam_mode_hides_answer(client, device):
    d = client.post("/api/exam/create", json={
        "device_id": device, "count": 25, "mode": "exam", "order": "seq"}).json()
    assert all("correct_answer" not in q and "explain" not in q for q in d["questions"])
    chunk = client.get(f"/api/exam/{d['exam_id']}/questions",
                       params={"device_id": device, "offset": 20, "limit": 50}).json()
    assert len(chunk["questions"]) == 5
    assert all("correct_answer" not in q and "explain" not in q for q in chunk["questions"])


def test_exam_chunk_validation(client, device):
    d = client.post("/api/exam/create", json={"device_id": device, "count": 3, "mode": "practice"}).json()
    eid = d["exam_id"]
    assert client.get(f"/api/exam/{eid}/questions",
                      params={"device_id": "other-device"}).status_code == 403
    assert client.get("/api/exam/nope/questions", params={"device_id": device}).status_code == 404
    c = client.get(f"/api/exam/{eid}/questions",
                   params={"device_id": device, "offset": -5, "limit": 999}).json()
    assert c["offset"] == 0 and c["limit"] == 50 and len(c["questions"]) == 3


def test_practice_progress_answer_idempotent(client, device):
    """练习逐题落库：答错进错题本；重复同步幂等不产生重复记录；查看解析不计错题"""
    d = client.post("/api/exam/create", json={
        "device_id": device, "seqs": [1, 2, 3], "mode": "practice", "scope": "错题重练"}).json()
    eid = d["exam_id"]
    body = {"exam_id": eid, "device_id": device, "seq": 1, "answer": "A"}
    r = client.post("/api/exam/answer", json=body).json()
    assert r["ok"] and r["correct"] is False and r["correct_answer"] == "C"
    client.post("/api/exam/answer", json=body)  # 离线重试重复同步
    recs = client.get("/api/records", params={"device_id": device}).json()
    assert recs["total"] == 1 and recs["items"][0]["seq"] == 1
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 1
    # 仅查看解析（未作答）：不写 records、不进错题本
    v = client.post("/api/exam/answer", json={
        "exam_id": eid, "device_id": device, "seq": 2, "answer": "", "viewed_explain": True}).json()
    assert v["viewed_explain"] is True and v["empty"] is True
    assert client.get("/api/records", params={"device_id": device}).json()["total"] == 1
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 1


def test_practice_answer_wrong_clears_mastered(client, device):
    d = client.post("/api/exam/create", json={
        "device_id": device, "seqs": [1, 2], "mode": "practice"}).json()
    eid = d["exam_id"]
    client.post("/api/submit", json={"device_id": device, "seq": 1, "answer": "A"})
    client.post("/api/wrong/master", json={"device_id": device, "seq": 1})
    assert client.get("/api/wrong", params={"device_id": device}).json()["total"] == 0
    client.post("/api/exam/answer", json={"exam_id": eid, "device_id": device, "seq": 1, "answer": "B"})
    w = client.get("/api/wrong", params={"device_id": device}).json()
    assert w["total"] == 1 and w["items"][0]["seq"] == 1
    assert client.get("/api/wrong/mastered", params={"device_id": device}).json()["total"] == 0


def test_practice_answer_validation(client, device):
    e = client.post("/api/exam/create", json={"device_id": device, "count": 2, "mode": "exam"}).json()
    r = client.post("/api/exam/answer", json={
        "exam_id": e["exam_id"], "device_id": device, "seq": e["seqs"][0], "answer": "A"})
    assert r.status_code == 400  # 考试模式不走逐题落库
    p = client.post("/api/exam/create", json={"device_id": device, "count": 2, "mode": "practice"}).json()
    eid = p["exam_id"]
    assert client.post("/api/exam/answer", json={
        "exam_id": eid, "device_id": "other-device", "seq": p["seqs"][0], "answer": "A"}).status_code == 403
    assert client.post("/api/exam/answer", json={
        "exam_id": eid, "device_id": device, "seq": 999999, "answer": "A"}).status_code == 404
    client.post("/api/exam/submit", json={"exam_id": eid, "device_id": device, "answers": []})
    assert client.post("/api/exam/answer", json={
        "exam_id": eid, "device_id": device, "seq": p["seqs"][0], "answer": "A"}).status_code == 400


def test_practice_submit_reconciles_records(client, device):
    """练习已逐题落库后交卷：按全量答案对账，不重复、不丢失；未作答仍不进入错题本"""
    d = client.post("/api/exam/create", json={
        "device_id": device, "seqs": [1, 2, 3], "mode": "practice", "scope": "错题重练"}).json()
    eid = d["exam_id"]
    client.post("/api/exam/answer", json={"exam_id": eid, "device_id": device, "seq": 1, "answer": "A"})
    correct1 = d["questions"][0]["correct_answer"]
    correct2 = d["questions"][1]["correct_answer"]
    res = client.post("/api/exam/submit", json={
        "exam_id": eid, "device_id": device,
        "answers": [{"seq": 1, "answer": "A"},
                    {"seq": 2, "answer": correct2},
                    {"seq": 3, "answer": ""}]}).json()
    assert res["total"] == 3 and res["correct"] == 1
    recs = client.get("/api/records", params={"device_id": device}).json()
    assert recs["total"] == 2
    assert sorted(x["seq"] for x in recs["items"]) == [1, 2]
    w = client.get("/api/wrong", params={"device_id": device}).json()
    assert [x["seq"] for x in w["items"]] == [1]
    assert correct1 != "A"
