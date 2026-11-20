/**
 * Универсальный клиент для AJAX/JSON-запросов к бэкенду Django (window.apiHelper).
 * Автоматически прикрепляет CSRF-токен, меняет курсор на 'wait'
 * и показывает ошибки через window.createModal.alert.
 *
 * Примеры использования:
 *   const data = await window.apiHelper.get('/api/get-template/?id=5');
 *   const res  = await window.apiHelper.post('/api/save/', { name: 'Блок' });
 */
(function (global) {
    'use strict';

    function getCsrfToken() {
        return document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
    }

    async function request(url, options = {}) {
        document.body.style.cursor = 'wait';
        try {
            const response = await fetch(url, {
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken':  getCsrfToken(),
                    ...(options.headers || {}),
                },
                ...options,
            });

            // Проверяем, что сервер вернул JSON, а не HTML-страницу ошибки (500/404)
            const contentType = response.headers.get('content-type') || '';
            if (!contentType.includes('application/json')) {
                throw new Error(`Ошибка сервера (${response.status}): неверный формат ответа`);
            }

            const data = await response.json();
            if (!response.ok || data.success === false) {
                throw new Error(data.error || data.message || 'Ошибка выполнения запроса');
            }
            return data;
        } catch (err) {
            if (global.createModal) {
                await global.createModal.alert(err.message, 'Ошибка создания окна');
            } else {
                alert(err.message);
            }
            return null;
        } finally {
            document.body.style.cursor = 'default';
        }
    }

    function get(url) {
        return request(url, { method: 'GET' });
    }

    function post(url, payload = {}) {
        return request(url, {
            method: 'POST',
            body:   JSON.stringify(payload),
        });
    }

    global.apiHelper = {
        request,
        get,
        post,
    };
})(window);