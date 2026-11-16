/**
 * Универсальный менеджер модальных окон и уведомлений (window.createModal).
 * Использует нативный <dialog> и стили .modal / .modal-body / .modal-actions из main.css.
 *
 * Методы:
 *   1. await window.createModal.alert('Сохранено успешно!', 'Готово');
 *   2. const ok = await window.createModal.confirm('Удалить запись?', 'Подтверждение');
 *   3. const values = await window.createModal.form({
 *          title: 'Создание прибора',
 *          fields: schemaArray,
 *          sources: sourcesMap,
 *          filterField: (f) => f.target !== 'PassportTemplate',
 *          submitText: 'Создать',
 *      }); // Вернёт объект values или null, если нажали «Отмена»
 */
(function (global) {
    'use strict';

    // =======================================================================
    // Shell: базовый <dialog class="modal">
    // =======================================================================
    function createDialogShell(titleText, maxWidth = '650px') {
        const dialog = document.createElement('dialog');
        dialog.className = 'modal';
        dialog.style.maxWidth = maxWidth;

        const h2 = document.createElement('h2');
        h2.textContent = titleText;
        dialog.appendChild(h2);

        const body = document.createElement('div');
        body.className = 'modal-body';
        dialog.appendChild(body);

        const actions = document.createElement('div');
        actions.className = 'modal-actions';
        dialog.appendChild(actions);

        document.body.appendChild(dialog);

        const cleanup = () => {
            if (dialog.open) dialog.close();
            dialog.remove();
        };

        return { dialog, body, actions, cleanup };
    }

    // =======================================================================
    // 1. Стилизованный ALERT
    // =======================================================================
    function showAlert(message, title = 'Уведомление') {
        return new Promise((resolve) => {
            const { dialog, body, actions, cleanup } = createDialogShell(title, '440px');

            const p = document.createElement('p');
            p.style.lineHeight = '1.5';
            p.style.fontSize   = 'var(--font-size-common)';
            p.textContent = message;
            body.appendChild(p);

            const okBtn = document.createElement('button');
            okBtn.type = 'button';
            okBtn.className = 'btn';
            okBtn.textContent = 'ОК';
            actions.appendChild(okBtn);

            const finish = () => {
                cleanup();
                resolve();
            };

            okBtn.addEventListener('click', finish);
            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish();
            });

            dialog.showModal();
            okBtn.focus();
        });
    }

    // =======================================================================
    // 2. Стилизованный CONFIRM
    // =======================================================================
    function showConfirm(
        message,
        title      = 'Подтверждение',
        okText     = 'Да',
        cancelText = 'Отмена'
    ) {
        return new Promise((resolve) => {
            const { dialog, body, actions, cleanup } = createDialogShell(title, '460px');

            const p = document.createElement('p');
            p.style.lineHeight = '1.5';
            p.style.fontSize   = 'var(--font-size-common)';
            p.textContent = message;
            body.appendChild(p);

            const okBtn = document.createElement('button');
            okBtn.type = 'button';
            okBtn.className = 'btn';
            okBtn.textContent = okText;

            const cancelBtn = document.createElement('button');
            cancelBtn.type = 'button';
            cancelBtn.className = 'btn';
            cancelBtn.textContent = cancelText;

            actions.appendChild(okBtn);
            actions.appendChild(cancelBtn);

            const finish = (result) => {
                cleanup();
                resolve(result);
            };

            okBtn.addEventListener('click', () => finish(true));
            cancelBtn.addEventListener('click', () => finish(false));
            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish(false);
            });

            dialog.showModal();
            cancelBtn.focus();
        });
    }

    // =======================================================================
    // 3. Модалка с динамической ФОРМОЙ по схеме полей
    // =======================================================================
    function showForm({
        title         = 'Создание',
        fields        = [],
        sources       = {},
        initialValues = {},
        filterField   = null,
        submitText    = 'Создать',
        cancelText    = 'Отмена',
    }) {
        return new Promise((resolve) => {
            const { dialog, body, actions, cleanup } = createDialogShell(title, '650px');
            const values        = { ...initialValues };
            const visibleFields = filterField ? fields.filter(filterField) : fields;

            const form = document.createElement('form');
            form.noValidate = true;
            body.appendChild(form);

            const submitBtn = document.createElement('button');
            submitBtn.type = 'submit';
            submitBtn.className = 'btn';
            submitBtn.textContent = submitText;

            const cancelBtn = document.createElement('button');
            cancelBtn.type = 'button';
            cancelBtn.className = 'btn';
            cancelBtn.textContent = cancelText;

            actions.appendChild(submitBtn);
            actions.appendChild(cancelBtn);

            const finish = (result) => {
                cleanup();
                resolve(result);
            };

            submitBtn.addEventListener('click', () => form.requestSubmit());

            cancelBtn.addEventListener('click', () => finish(null));
            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish(null);
            });

            form.addEventListener('submit', async (e) => {
                e.preventDefault();

                for (const f of visibleFields) {
                    if (f.required && !String(values[f.key] ?? '').trim()) {
                        await showAlert(
                            `Заполните обязательное поле: «${f.title}»`,
                            'Внимание'
                        );
                        form.querySelector(`[data-field-key="${f.key}"]`)?.focus();
                        return;
                    }
                }

                finish(values);
            });

            // Вся отрисовка полей и каскадная фильтрация списков теперь делаются здесь:
            global.createForm.render({
                container:  form,
                fields:     visibleFields,
                values:     values,
                sources:    sources,
                isEditMode: true,
            });

            dialog.showModal();
        });
    }

    // =======================================================================
    // Публичный API
    // =======================================================================
    global.createModal = {
        alert:   showAlert,
        confirm: showConfirm,
        form:    showForm,
    };
})(window);