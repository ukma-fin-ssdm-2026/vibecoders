/* Код цього файлу написано ШІ-агентом Antigravity (Gemini). Верифіковано автоматичними тестами (test_web.py, test_web_app_js.py, reliability/test_reliability_frontend.py) і переглядом у pull request. */

(function () {
  'use strict';

  var fallbackStorage = {};

  var App = {
    API_TIMEOUT_MS: 15000,

    ROLE_LABELS: {
      player: 'Гравець',
      master: 'Майстер',
      owner: 'Власник'
    },

    NAV: [
      { label: 'Ігри', href: 'games.html', roles: [] },
      { label: 'Календар кімнат', href: 'calendar.html', roles: ['player', 'master', 'owner'] },
      { label: 'Створити гру', href: 'create-game.html', roles: ['master', 'owner'] },
      { label: 'Сповіщення', href: 'notifications.html', roles: ['player', 'master', 'owner'] },
      { label: 'Профіль', href: 'profile.html', roles: ['player', 'master', 'owner'] },
      { label: 'Адміністрування', href: 'admin.html', roles: ['owner'] }
    ],

    getSession: function () {
      try {
        var token = localStorage.getItem('access_token');
        var role = localStorage.getItem('user_role');
        if (token) {
          return { token: token, role: role || '' };
        }
      } catch (e) {
        if (fallbackStorage.access_token) {
          return { token: fallbackStorage.access_token, role: fallbackStorage.user_role || '' };
        }
      }
      return null;
    },

    saveSession: function (token, role) {
      try {
        localStorage.setItem('access_token', token);
        localStorage.setItem('user_role', role);
      } catch (e) {
        fallbackStorage.access_token = token;
        fallbackStorage.user_role = role;
      }
    },

    clearSession: function () {
      try {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user_role');
      } catch (e) {
        delete fallbackStorage.access_token;
        delete fallbackStorage.user_role;
      }
      try {
        sessionStorage.removeItem('user_me');
      } catch (e) {}
    },

    getMe: async function () {
      var session = App.getSession();
      if (!session || !session.token) {
        return null;
      }
      try {
        var cached = sessionStorage.getItem('user_me');
        if (cached) {
          return JSON.parse(cached);
        }
      } catch (e) {}

      try {
        var user = await App.api('GET', '/users/me');
        if (user && user.id) {
          try {
            sessionStorage.setItem('user_me', JSON.stringify(user));
          } catch (e) {}
          if (typeof document !== 'undefined' && document.getElementById) {
            var nameEl = document.getElementById('header-user-name');
            if (nameEl) {
              nameEl.textContent = user.name || '';
            }
          }
          return user;
        }
        return null;
      } catch (err) {
        if (err && err.status === 401) {
          // Сесія недійсна: api() уже очистив її, для виклику це «користувача немає».
          return null;
        }
        // 503, тайм-аут, мережевий збій: це не «немає користувача». Логуємо й віддаємо помилку
        // викликачеві, щоб він показав збій, а не вдавав, що сесія закінчилась (R-13).
        if (typeof console !== 'undefined' && console.error) {
          console.error('getMe failed:', err && err.code, err && err.message);
        }
        throw err;
      }
    },

    formatDateTime: function (isoString) {
      if (!isoString) return '';
      var date = new Date(isoString);
      if (Number.isNaN(date.getTime())) return String(isoString);
      try {
        var formatter = new Intl.DateTimeFormat('uk-UA', {
          day: 'numeric',
          month: 'short',
          year: 'numeric',
          hour: '2-digit',
          minute: '2-digit'
        });
        return formatter.format(date);
      } catch (e) {
        return date.toLocaleString();
      }
    },

    formatSlot: function (startsAt, durationMinutes) {
      if (!startsAt) return '';
      var start = new Date(startsAt);
      if (Number.isNaN(start.getTime())) return '';
      var duration = Number.parseInt(durationMinutes, 10) || 0;
      var end = new Date(start.getTime() + duration * 60000);

      function pad(n) {
        return n < 10 ? '0' + n : String(n);
      }

      var startStr = pad(start.getHours()) + ':' + pad(start.getMinutes());
      var endStr = pad(end.getHours()) + ':' + pad(end.getMinutes());
      return startStr + '–' + endStr;
    },

    formatShortDate: function (isoString, includeYear) {
      if (!isoString) return '';
      var date = new Date(isoString);
      if (Number.isNaN(date.getTime())) return String(isoString);
      var weekdays = ['Нд', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб'];
      var months = [
        'січня', 'лютого', 'березня', 'квітня', 'травня', 'червня',
        'липня', 'серпня', 'вересня', 'жовтня', 'листопада', 'грудня'
      ];
      var base = weekdays[date.getDay()] + ', ' + date.getDate() + ' ' + months[date.getMonth()];
      return includeYear ? base + ' ' + date.getFullYear() : base;
    },

    pluralizeGames: function (count) {
      var mod10 = count % 10;
      var mod100 = count % 100;
      if (mod10 === 1 && mod100 !== 11) return count + ' гра';
      if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return count + ' ігри';
      return count + ' ігор';
    },

    el: function (tag, attrs, children) {
      var elem = document.createElement(tag);
      if (attrs) {
        for (var key in attrs) {
          if (Object.prototype.hasOwnProperty.call(attrs, key)) {
            if (key.indexOf('on') === 0 && typeof attrs[key] === 'function') {
              elem.addEventListener(key.slice(2).toLowerCase(), attrs[key]);
            } else if (key === 'className') {
              elem.className = attrs[key];
            } else {
              elem.setAttribute(key, attrs[key]);
            }
          }
        }
      }
      if (children !== undefined && children !== null) {
        if (!Array.isArray(children)) {
          children = [children];
        }
        for (var i = 0; i < children.length; i++) {
          var child = children[i];
          if (child === null || child === undefined) continue;
          if (typeof child === 'string' || typeof child === 'number') {
            elem.appendChild(document.createTextNode(String(child)));
          } else if (child.nodeType) {
            elem.appendChild(child);
          }
        }
      }
      return elem;
    },

    api: async function (method, path, body, opts) {
      var session = App.getSession();
      var headers = {};
      var options = {
        method: method,
        headers: headers
      };

      if (session && session.token) {
        headers['Authorization'] = 'Bearer ' + session.token;
      }

      if (body !== undefined && body !== null) {
        if (typeof FormData !== 'undefined' && body instanceof FormData) {
          // Без Content-Type: браузер сам додасть boundary для multipart (X5).
          options.body = body;
        } else {
          headers['Content-Type'] = 'application/json';
          options.body = JSON.stringify(body);
        }
      }
      var wantBlob = !!(opts && opts.blob);

      var cleanPath = path.charAt(0) === '/' ? path : '/' + path;

      // Тайм-аут (R-12): без нього запит до «сплячого» сервера висить безкінечно.
      // Таймер діє і на читання тіла відповіді та знімається в finally.
      var timedOut = false;
      var timer = null;
      if (typeof AbortController === 'function' && typeof setTimeout === 'function') {
        var controller = new AbortController();
        options.signal = controller.signal;
        timer = setTimeout(function () {
          timedOut = true;
          controller.abort();
        }, App.API_TIMEOUT_MS);
      }

      function timeoutError() {
        var toError = new Error('Сервер не відповів вчасно. Спробуйте ще раз');
        toError.status = 0;
        toError.code = 'TIMEOUT';
        return toError;
      }

      var response;
      var data = null;
      try {
        try {
          response = await fetch('/api/v1' + cleanPath, options);
        } catch (networkErr) {
          if (timedOut) {
            throw timeoutError();
          }
          var netError = new Error('Помилка мережі: ' + networkErr.message);
          netError.status = 0;
          netError.code = 'NETWORK_ERROR';
          throw netError;
        }

        if (wantBlob && response.ok) {
          data = await response.blob();
        } else if (response.status !== 204) {
          var contentType = response.headers.get('content-type');
          if (contentType && contentType.indexOf('application/json') !== -1) {
            try {
              data = await response.json();
            } catch (e) {
              data = null;
            }
          } else {
            try {
              var text = await response.text();
              if (text) data = JSON.parse(text);
            } catch (e) {
              data = null;
            }
          }
        }
      } finally {
        if (timer !== null) {
          clearTimeout(timer);
        }
      }

      if (timedOut) {
        // Таймер спрацював під час читання тіла: часткова відповідь не є результатом.
        throw timeoutError();
      }

      if (response.status === 204) {
        return null;
      }

      if (!response.ok) {
        if (response.status === 401 && session && session.token) {
          App.clearSession();
          var currentPath = (typeof window !== 'undefined' && window.location && window.location.pathname) || '';
          var page = currentPath.substring(currentPath.lastIndexOf('/') + 1) || 'index.html';
          var currentSearch = (typeof window !== 'undefined' && window.location && window.location.search) || '';
          var nextTarget = page + currentSearch;
          if (page === 'login.html' || page === 'register.html') {
            window.location.href = 'login.html';
          } else {
            window.location.href = 'login.html?next=' + encodeURIComponent(nextTarget);
          }
        }

        var errCode = (data && data.error && data.error.code) || 'HTTP_' + response.status;
        var errMsg = (data && data.error && data.error.message) || response.statusText || 'Помилка запиту';
        var errDetails = (data && data.error && data.error.details) || [];
        var retryAfterHeader = response.headers.get('Retry-After');
        var retryAfter = retryAfterHeader ? Number.parseInt(retryAfterHeader, 10) : null;

        var err = new Error(errMsg);
        err.status = response.status;
        err.code = errCode;
        err.details = errDetails;
        err.retryAfter = retryAfter;
        throw err;
      }

      return data;
    },

    AVATAR_TYPES: ['image/png', 'image/jpeg', 'image/webp'],
    AVATAR_MAX_BYTES: 1024 * 1024,

    // X5: швидка перевірка до відправки; остаточну перевірку за байтами робить сервер.
    validateAvatarFile: function (file) {
      if (!file) return 'Оберіть файл зображення';
      if (App.AVATAR_TYPES.indexOf(file.type) === -1) {
        return 'Підтримуються лише PNG, JPEG і WebP';
      }
      if (file.size > App.AVATAR_MAX_BYTES) {
        return 'Розмір аватара не може перевищувати 1 МБ';
      }
      return null;
    },

    uploadAvatar: function (file) {
      var form = new FormData();
      form.append('file', file);
      return App.api('POST', '/users/me/avatar', form);
    },

    deleteAvatar: function () {
      return App.api('DELETE', '/users/me/avatar');
    },

    // Зображення потребує заголовка Bearer, тому <img src> не підходить: беремо blob через fetch.
    // 404 (аватара немає) повертає null.
    fetchAvatarBlob: async function (userId) {
      try {
        return await App.api('GET', '/users/' + encodeURIComponent(userId) + '/avatar', null, { blob: true });
      } catch (err) {
        if (err && err.status === 404) return null;
        throw err;
      }
    },

    describeError: function (err) {
      if (!err) return '';
      if (err.status === 429) {
        if (typeof err.retryAfter === 'number' && err.retryAfter > 0) {
          return 'Забагато невдалих спроб входу. Спробуйте через ' + err.retryAfter + ' с';
        }
        return 'Забагато невдалих спроб входу. Спробуйте пізніше';
      }
      if (err.status === 503 || err.code === 'SERVICE_UNAVAILABLE') {
        if (typeof err.retryAfter === 'number' && err.retryAfter > 0) {
          return 'Сервіс тимчасово недоступний. Спробуйте через ' + err.retryAfter + ' с';
        }
        return 'Сервіс тимчасово недоступний. Спробуйте пізніше';
      }
      if (err.code === 'TIMEOUT') {
        return 'Сервер не відповів вчасно. Спробуйте пізніше';
      }
      if (err.code === 'NETWORK_ERROR') {
        return 'Не вдалося з\'єднатися із сервером. Перевірте підключення до інтернету';
      }
      return err.message || 'Виникла невідома помилка';
    },

    showError: function (err, container) {
      if (!container) return;
      while (container.firstChild) {
        container.removeChild(container.firstChild);
      }

      if (!err) {
        container.style.display = 'none';
        return;
      }

      container.style.display = 'block';
      var messageText = App.describeError(err);

      var msgNode = document.createTextNode(messageText);
      container.appendChild(msgNode);

      if (err.details && Array.isArray(err.details) && err.details.length > 0) {
        var list = App.el('ul', { className: 'error-details' });
        for (var i = 0; i < err.details.length; i++) {
          var detail = err.details[i];
          var detailText = (detail.field ? detail.field + ': ' : '') + (detail.message || '');
          list.appendChild(App.el('li', {}, detailText));
        }
        container.appendChild(list);
      }
    },

    renderNav: function (container) {
      var navElem = container || document.getElementById('nav-container');
      if (!navElem) return;
      while (navElem.firstChild) {
        navElem.removeChild(navElem.firstChild);
      }

      var session = App.getSession();
      var currentRole = session ? session.role : null;
      var isGuest = !session;

      var currentPath = window.location.pathname;
      var currentPage = currentPath.substring(currentPath.lastIndexOf('/') + 1) || 'index.html';

      var ul = App.el('ul', { className: 'nav-list' });

      for (var i = 0; i < App.NAV.length; i++) {
        var item = App.NAV[i];
        var isVisible = false;

        if (!item.roles || item.roles.length === 0) {
          isVisible = true;
        } else if (item.roles.indexOf('guest') !== -1 && isGuest) {
          isVisible = true;
        } else if (currentRole && item.roles.indexOf(currentRole) !== -1) {
          isVisible = true;
        }

        if (!isVisible) continue;

        var li = App.el('li', { className: 'nav-item' });
        var linkClasses = 'nav-link';
        if (
          item.href === currentPage ||
          (currentPage === 'game.html' && item.href === 'games.html')
        ) {
          linkClasses += ' active';
        }
        var a = App.el('a', {
          href: item.href,
          className: linkClasses
        }, item.label);
        li.appendChild(a);
        ul.appendChild(li);
      }

      navElem.appendChild(ul);

      if (navElem.parentNode) {
        var existingUserArea = document.getElementById('header-user');
        if (existingUserArea && existingUserArea.parentNode) {
          existingUserArea.parentNode.removeChild(existingUserArea);
        }

        var userArea = App.el('div', { id: 'header-user', className: 'header-user' });
        if (isGuest) {
          var loginClasses = 'nav-link' + (currentPage === 'login.html' ? ' active' : '');
          var registerClasses = 'nav-link' + (currentPage === 'register.html' ? ' active' : '');
          userArea.appendChild(App.el('a', { href: 'login.html', className: loginClasses }, 'Увійти'));
          userArea.appendChild(App.el('a', { href: 'register.html', className: registerClasses }, 'Зареєструватися'));
        } else {
          var cachedName = '';
          try {
            var cachedMe = sessionStorage.getItem('user_me');
            if (cachedMe) {
              var parsedMe = JSON.parse(cachedMe);
              cachedName = (parsedMe && parsedMe.name) || '';
            }
          } catch (e) {}

          var roleLabel = App.ROLE_LABELS[currentRole] || currentRole || '';
          var identity = App.el('div', { className: 'header-user-identity' }, [
            App.el('span', { id: 'header-user-name', className: 'header-user-name' }, cachedName),
            App.el('span', { className: 'header-role-badge' }, roleLabel)
          ]);
          userArea.appendChild(identity);

          var logoutBtn = App.el('button', {
            type: 'button',
            className: 'nav-link nav-btn-logout',
            onclick: function () {
              App.clearSession();
              window.location.href = 'index.html';
            }
          }, 'Вийти');
          userArea.appendChild(logoutBtn);
        }

        navElem.parentNode.appendChild(userArea);
      }
    }
  };

  window.App = App;
})();
