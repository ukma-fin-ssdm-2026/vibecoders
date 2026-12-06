"""Node.js-тести клієнтської логіки веб-інтерфейсу (app.js).

Код цього файлу написано ШІ-агентом Antigravity (Gemini). Верифіковано автоматичними тестами
(test_web.py, test_web_app_js.py, reliability/test_reliability_frontend.py) і переглядом у pull request.
"""

import json
import subprocess

import pytest

from tests.node_harness import APP_JS, NODE, needs_node, run_node


@pytest.mark.technical
@needs_node
def test_app_date_and_retry_after_helpers_keep_their_behavior():
    script = """
const fs = require('fs');
const vm = require('vm');

const response = {
  ok: false,
  status: 429,
  statusText: 'Too Many Requests',
  headers: {
    get(name) {
      if (name === 'content-type') return 'application/json';
      if (name === 'Retry-After') return '30 seconds';
      return null;
    }
  },
  json: async () => ({ error: { code: 'RATE_LIMITED', message: 'Wait' } })
};
const context = {
  window: {},
  fetch: async () => response
};
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), context);

(async () => {
  const app = context.window.App;
  let retryAfter;
  try {
    await app.api('GET', '/test');
  } catch (error) {
    retryAfter = error.retryAfter;
  }
  console.log(JSON.stringify({
    invalidDate: app.formatDateTime('not-a-date'),
    invalidSlot: app.formatSlot('not-a-date', '90 minutes'),
    slot: app.formatSlot('2026-01-02T10:00:00', '90 minutes'),
    retryAfter
  }));
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
"""

    completed = subprocess.run(
        [NODE, "-e", script, str(APP_JS)],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert json.loads(completed.stdout) == {
        "invalidDate": "not-a-date",
        "invalidSlot": "",
        "slot": "10:00–11:30",
        "retryAfter": 30,
    }


@pytest.mark.technical
@needs_node
def test_show_error_409_renders_server_message_and_details():
    result = run_node(
        """
(async () => {
  const payload = {
    error: {
      code: 'ROOM_BUSY',
      message: 'Кімната зайнята',
      details: [{ field: 'starts_at', message: 'Перетин із іншою грою' }]
    }
  };
  const { app } = load({ fetch: async () => jsonResponse(409, payload) });
  const container = makeElement('div');
  try {
    await app.api('PATCH', '/games/game_1', {});
  } catch (err) {
    app.showError(err, container);
  }
  console.log(JSON.stringify({
    display: container.style.display,
    messageText: container.children[0].textContent,
    listClass: container.children[1].className,
    detailText: container.children[1].children[0].children[0].textContent
  }));
})();
"""
    )

    assert result["display"] == "block"
    assert result["messageText"] == "Кімната зайнята"
    assert result["listClass"] == "error-details"
    assert result["detailText"] == "starts_at: Перетин із іншою грою"


@pytest.mark.technical
@needs_node
@pytest.mark.parametrize(
    "status, retry_after, expected",
    [
        (429, "45", "Забагато невдалих спроб входу. Спробуйте через 45 с"),
        (429, None, "Забагато невдалих спроб входу. Спробуйте пізніше"),
        (503, "12", "Сервіс тимчасово недоступний. Спробуйте через 12 с"),
        (503, None, "Сервіс тимчасово недоступний. Спробуйте пізніше"),
    ],
)
def test_show_error_429_and_503_with_and_without_retry_after(status, retry_after, expected):
    result = run_node(
        """
(async () => {
  const status = Number(process.argv[2]);
  const retryAfter = process.argv[3];
  const headers = retryAfter ? { 'Retry-After': retryAfter } : {};
  const { app } = load({
    fetch: async () => jsonResponse(status, { error: { code: 'ERR', message: 'raw' } }, headers)
  });
  const container = makeElement('div');
  try {
    await app.api('GET', '/games');
  } catch (err) {
    app.showError(err, container);
  }
  console.log(JSON.stringify({
    display: container.style.display,
    text: container.children[0].textContent
  }));
})();
""",
        str(status),
        retry_after or "",
    )

    assert result["display"] == "block"
    assert result["text"] == expected


@pytest.mark.technical
@needs_node
def test_show_error_timeout_via_abortable_fetch():
    result = run_node(
        """
(async () => {
  const { app } = load({ fetch: (url, opts) => abortable(opts) });
  app.API_TIMEOUT_MS = 20;
  const container = makeElement('div');
  let caughtCode = null;
  try {
    await app.api('GET', '/games');
  } catch (err) {
    caughtCode = err.code;
    app.showError(err, container);
  }
  console.log(JSON.stringify({
    caughtCode,
    display: container.style.display,
    text: container.children[0].textContent
  }));
})();
"""
    )

    assert result["caughtCode"] == "TIMEOUT"
    assert result["display"] == "block"
    assert result["text"] == "Сервер не відповів вчасно. Спробуйте пізніше"


@pytest.mark.technical
@needs_node
def test_show_error_network_error_is_distinct_from_timeout():
    result = run_node(
        """
(async () => {
  const { app } = load({
    fetch: async () => { throw new Error('ECONNREFUSED'); }
  });
  const container = makeElement('div');
  let caughtCode = null;
  try {
    await app.api('GET', '/games');
  } catch (err) {
    caughtCode = err.code;
    app.showError(err, container);
  }
  console.log(JSON.stringify({
    caughtCode,
    display: container.style.display,
    text: container.children[0].textContent
  }));
})();
"""
    )

    assert result["caughtCode"] == "NETWORK_ERROR"
    assert result["display"] == "block"
    assert result["text"] == "Не вдалося з'єднатися із сервером. Перевірте підключення до інтернету"
    assert "TIMEOUT" not in result["text"]


@pytest.mark.technical
@needs_node
@pytest.mark.parametrize("has_session", [True, False])
def test_api_401_redirects_and_clears_session_only_when_session_exists(has_session):
    result = run_node(
        """
(async () => {
  const hasSession = process.argv[2] === 'true';
  const { app, context } = load({
    window: { location: { pathname: '/app/create-game.html', search: '?id=game_1', href: '' } },
    fetch: async () => jsonResponse(401, { error: { code: 'UNAUTHORIZED', message: 'Недійсний токен' } })
  });
  if (hasSession) {
    context.localStorage.setItem('access_token', 'tok-123');
    context.localStorage.setItem('user_role', 'master');
    context.sessionStorage.setItem('user_me', '{"id":"user_1"}');
  }
  const res = await outcome(app.api('GET', '/games/game_1'));
  console.log(JSON.stringify({
    res,
    href: context.window.location.href,
    token: context.localStorage.getItem('access_token'),
    role: context.localStorage.getItem('user_role'),
    userMe: context.sessionStorage.getItem('user_me')
  }));
})();
""",
        "true" if has_session else "false",
    )

    assert result["res"]["error"]["status"] == 401
    if has_session:
        assert result["href"] == "login.html?next=create-game.html%3Fid%3Dgame_1"
        assert result["token"] is None
        assert result["role"] is None
        assert result["userMe"] is None
    else:
        assert result["href"] == ""


@pytest.mark.technical
@needs_node
def test_show_error_null_hides_and_clears_container():
    result = run_node(
        """
(() => {
  const { app } = load({});
  const container = makeElement('div');
  app.showError(new Error('Тимчасова помилка'), container);
  const shownDisplay = container.style.display;
  const shownChildren = container.children.length;
  app.showError(null, container);
  console.log(JSON.stringify({
    shownDisplay,
    shownChildren,
    hiddenDisplay: container.style.display,
    hiddenChildren: container.children.length,
    firstChild: container.firstChild
  }));
})();
"""
    )

    assert result["shownDisplay"] == "block"
    assert result["shownChildren"] == 1
    assert result["hiddenDisplay"] == "none"
    assert result["hiddenChildren"] == 0
    assert result["firstChild"] is None


@pytest.mark.technical
@needs_node
def test_calendar_room_filter_by_room_id():
    calendar_html = APP_JS.parent / "calendar.html"
    script = """
const fs = require('fs');
const vm = require('vm');

const html = fs.readFileSync(process.argv[1], 'utf8');
const match = html.match(/function filterCalendarRooms\\(rooms, selectedRoomId\\) \\{[\\s\\S]*?\\n      \\}/);
if (!match) {
  throw new Error('filterCalendarRooms not found in calendar.html');
}
const context = {};
vm.runInNewContext(match[0], context);

const rooms = [
  { room_id: 'room_1', name: 'Зала «Дракон»' },
  { room_id: 'room_2', name: 'Зала «Лабіринт»' },
  { room_id: 'room_3', name: 'Кімната «Таверна»' }
];

console.log(JSON.stringify({
  all: context.filterCalendarRooms(rooms, '').map((r) => r.room_id),
  single: context.filterCalendarRooms(rooms, 'room_2').map((r) => r.room_id),
  missing: context.filterCalendarRooms(rooms, 'room_missing')
}));
"""

    completed = subprocess.run(
        [NODE, "-e", script, str(calendar_html)],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert json.loads(completed.stdout) == {
        "all": ["room_1", "room_2", "room_3"],
        "single": ["room_2"],
        "missing": [],
    }


@needs_node
@pytest.mark.requirement("FR-012")
def test_avatar_file_validation_rejects_wrong_type_and_large_files():
    result = run_node(
        """
const { app } = load({});
console.log(JSON.stringify({
  ok: app.validateAvatarFile({ type: 'image/png', size: 1024 }),
  webp: app.validateAvatarFile({ type: 'image/webp', size: 1024 * 1024 }),
  svg: app.validateAvatarFile({ type: 'image/svg+xml', size: 10 }),
  big: app.validateAvatarFile({ type: 'image/jpeg', size: 1024 * 1024 + 1 }),
  none: app.validateAvatarFile(null)
}));
"""
    )

    assert result["ok"] is None
    assert result["webp"] is None
    assert result["svg"] == "Підтримуються лише PNG, JPEG і WebP"
    assert result["big"] == "Розмір аватара не може перевищувати 1 МБ"
    assert result["none"] == "Оберіть файл зображення"


@needs_node
@pytest.mark.requirement("FR-012")
def test_upload_avatar_sends_form_data_without_json_content_type():
    result = run_node(
        """
(async () => {
  let seen = null;
  const { app } = load({
    FormData,
    fetch: async (url, opts) => {
      seen = { url, method: opts.method, headers: opts.headers, isForm: opts.body instanceof FormData };
      return { ok: true, status: 204, statusText: 'No Content', headers: { get: () => null } };
    }
  });
  app.saveSession('tok', 'player');
  const file = new Blob([new Uint8Array([1, 2, 3])], { type: 'image/png' });
  await app.uploadAvatar(file);
  console.log(JSON.stringify(seen));
})();
"""
    )

    assert result["url"] == "/api/v1/users/me/avatar"
    assert result["method"] == "POST"
    assert result["isForm"] is True
    assert "Content-Type" not in result["headers"]


@needs_node
@pytest.mark.requirement("FR-012")
def test_fetch_avatar_blob_returns_blob_with_bearer_and_null_on_404():
    result = run_node(
        """
(async () => {
  const calls = [];
  let status = 200;
  const { app } = load({
    fetch: async (url, opts) => {
      calls.push({ url, auth: opts.headers['Authorization'] || null });
      if (status === 404) {
        return jsonResponse(404, { error: { code: 'AVATAR_NOT_FOUND', message: 'Аватар не знайдено' } });
      }
      return {
        ok: true, status: 200, statusText: 'OK',
        headers: { get: () => 'image/png' },
        blob: async () => 'BLOB'
      };
    }
  });
  app.saveSession('tok', 'player');
  const found = await app.fetchAvatarBlob('user_1');
  status = 404;
  const missing = await app.fetchAvatarBlob('user_1');
  console.log(JSON.stringify({ found, missing, calls }));
})();
"""
    )

    assert result["found"] == "BLOB"
    assert result["missing"] is None
    assert result["calls"][0]["url"] == "/api/v1/users/user_1/avatar"
    assert result["calls"][0]["auth"] == "Bearer tok"


@needs_node
@pytest.mark.requirement("FR-012")
@pytest.mark.parametrize(
    "status, code, message",
    [
        (413, "PAYLOAD_TOO_LARGE", "Розмір аватара не може перевищувати 1 МБ"),
        (415, "UNSUPPORTED_MEDIA_TYPE", "Підтримуються лише PNG, JPEG і WebP"),
        (403, "FORBIDDEN", "Доступ заборонено"),
    ],
)
def test_show_error_for_avatar_413_415_403(status, code, message):
    result = run_node(
        """
(async () => {
  const status = Number(process.argv[2]);
  const payload = { error: { code: process.argv[3], message: process.argv[4] } };
  const { app } = load({ FormData, fetch: async () => jsonResponse(status, payload) });
  const container = makeElement('div');
  try {
    await app.uploadAvatar(new Blob(['x'], { type: 'image/png' }));
  } catch (err) {
    app.showError(err, container);
  }
  console.log(JSON.stringify({ display: container.style.display, text: container.children[0].textContent }));
})();
""",
        str(status),
        code,
        message,
    )

    assert result["display"] == "block"
    assert result["text"] == message
