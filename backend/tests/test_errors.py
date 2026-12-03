"""라우팅 단계의 오류도 공통 오류 형식({code, message, server_now})으로 돌려준다(ADR 0023)."""


def test_unknown_path_uses_common_error_format(api):
    response = api.client.get("/nope")
    assert response.status_code == 404
    assert response.json() == {
        "code": "NOT_FOUND",
        "message": "요청한 주소를 찾을 수 없습니다.",
        "server_now": "2026-12-02T14:00:00+09:00",
    }


def test_wrong_method_uses_common_error_format_and_keeps_allow_header(api):
    response = api.client.delete("/me/usage", headers={"X-Student-No": "2026000001"})
    assert response.status_code == 405
    assert response.json()["code"] == "METHOD_NOT_ALLOWED"
    assert "GET" in response.headers["allow"]
