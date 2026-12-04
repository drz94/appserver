/**
 * Модалка отметки о выполнении операции (window.createModal.completion).
 * Вынесена из create-modal.js: файл самодостаточный (свой dialog-shell
 * с той же разметкой), регистрирует себя на window.createModal —
 * поэтому подключается ПОСЛЕ create-modal.js.
 *
 *   const values = await window.createModal.completion({
 *       operationLabel: '010 — Размагничивание',
 *       norm: 'Соотв',
 *       values: {},                       // предзаполнение из row.completion
 *       roleOptions, employeeOptions, btkEmployeeOptions,
 *   }); // объект values или null при «Отмена»
 *
 * Галочка не ставится без ФИО — контрол просто disabled, без алертов.
 * Все строки — три колонки равной ширины (сетка .modal--completion в CSS).
 */
(function (global) {
    'use strict';

    // Локальная копия shell — та же разметка, что в create-modal.js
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

    function showCompletion({
        title              = 'Подтвердить выполнение',
        operationLabel     = '',
        norm               = '',
        values             = {},
        roleOptions        = [],
        employeeOptions    = [],
        btkEmployeeOptions = [],
        employeesByRole    = {},
        submitText         = 'Подтвердить',
        cancelText         = 'Отмена',
    }) {
        return new Promise((resolve) => {
            const { dialog, body, actions, cleanup } = createDialogShell(title, '860px');
            dialog.classList.add('modal--completion');
            dialog.style.width = 'min(860px, 94vw)';

            const today = new Date().toISOString().slice(0, 10);
            if (!values.executor_date) values.executor_date = today;
            if (!values.btk_date)      values.btk_date      = today;
            if (!values.actual)        values.actual        = 'Соотв';
            if (!values.btk_actual)    values.btk_actual    = 'Соотв';

            const tickBoxes = [];
            function syncTicks() {
                tickBoxes.forEach((box) => {
                    box.disabled = !String(values[box._dependsKey] || '').trim();
                    // Галочка не живёт без ФИО — снимаем молча, без алертов
                    if (box.disabled && values[box.dataset.fieldKey]) {
                        values[box.dataset.fieldKey] = false;
                        box.classList.remove('tick-control--checked');
                        box.setAttribute('aria-pressed', 'false');
                    }
                });
            }

            const makeGroup = (labelText, ...controls) => {
                const group = document.createElement('div');
                group.className = 'field-group';
                const label = document.createElement('label');
                label.textContent = `${labelText}:`;
                group.appendChild(label);
                controls.forEach((c) => group.appendChild(c));
                body.appendChild(group);
                return group;
            };

            const makeDisplay = (text, extraClass = '') => {
                const div = document.createElement('div');
                div.className = extraClass
                    ? `form-control-display ${extraClass}`
                    : 'form-control-display';
                div.textContent = text || '—';
                return div;
            };

            const fillSelect = (select, options, selectedValue = '') => {
                select.innerHTML = '';
                const empty = document.createElement('option');
                empty.value = '';
                empty.textContent = '— Не выбрано —';
                select.appendChild(empty);
                (options || []).forEach((opt) => {
                    const o = document.createElement('option');
                    o.value = String(opt.value ?? '');
                    o.textContent = opt.label ?? o.value;
                    if (String(opt.value ?? '') === String(selectedValue ?? '')) o.selected = true;
                    select.appendChild(o);
                });
            };

            const makeSelect = (key, options) => {
                const select = document.createElement('select');
                select.className = 'form-control';
                select.dataset.fieldKey = key;
                fillSelect(select, options, values[key]);
                select.addEventListener('change', () => {
                    values[key] = select.value;
                    syncTicks();
                });
                return select;
            };

            const makeDate = (key) => {
                const input = document.createElement('input');
                input.type = 'date';
                input.className = 'form-control';
                input.dataset.fieldKey = key;
                input.max = today;  // общее правило: дата не в будущем
                input.value = values[key] || '';
                input.addEventListener('input', () => { values[key] = input.value; });
                return input;
            };

            const makeText = (key) => {
                const input = document.createElement('input');
                input.type = 'text';
                input.className = 'form-control';
                input.dataset.fieldKey = key;
                input.value = values[key] || '';
                input.addEventListener('input', () => { values[key] = input.value; });
                return input;
            };

            // Контрол «галочка» — общий из createForm, блокировка без ФИО — здесь
            const makeTick = (key, dependsKey) => {
                const box = global.createForm.createControl(
                    { key, type: 'tick' },
                    { allFields: [], values, sources: {}, isEditMode: true, container: body }
                );
                box.title = 'Подтвердить выполнение';
                box._dependsKey = dependsKey;
                tickBoxes.push(box);
                return box;
            };

            // --- Контекст и исполнитель ---
            const opDisplay = makeDisplay(operationLabel);
            opDisplay.style.gridColumn = '2 / -1';      // операция на всю ширину колонок
            makeGroup('Операция', opDisplay);

            const dividerTop = document.createElement('div');
            dividerTop.className = 'form-divider';
            body.appendChild(dividerTop);

            // ФИО исполнителя зависит от выбранной роли (каскад):
            // роль из паспорта → ФИО этой роли; роль меняем — список пересобирается
            const roleOptionsFor = () => employeesByRole[values.responsible_role] || employeeOptions;

            const roleSelect = makeSelect('responsible_role', roleOptions);
            const execSelect = makeSelect('executor_id', roleOptionsFor());

            roleSelect.addEventListener('change', () => {
                values.executor_id = '';            // каскад: смена родителя сбрасывает потомка
                fillSelect(execSelect, roleOptionsFor(), '');
                syncTicks();                        // галочка молча снимется без ФИО
            });

            makeGroup('Исполнитель', roleSelect, execSelect, makeDate('executor_date'));

            // Страховка для старых данных: если сохранённый исполнитель не входит
            // в роль из паспорта — показываем всех, чтобы значение не потерялось
            if (values.executor_id
                && !roleOptionsFor().some(o => String(o.value) === String(values.executor_id))) {
                fillSelect(execSelect, employeeOptions, values.executor_id);
            }

            makeGroup('Норма / Получено',
                makeDisplay(norm),
                makeText('actual'),
                makeTick('is_ok', 'executor_id'));

            const divider = document.createElement('div');
            divider.className = 'form-divider';
            body.appendChild(divider);

            // --- БТК ---
            makeGroup('БТК',
                makeDisplay('БТК', 'form-control-display--field'),
                makeSelect('btk_id', btkEmployeeOptions),
                makeDate('btk_date'));

            makeGroup('Норма / Получено',
                makeDisplay(norm),
                makeText('btk_actual'),
                makeTick('btk_is_ok', 'btk_id'));

            syncTicks();

            const submitBtn = document.createElement('button');
            submitBtn.type = 'button';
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

            submitBtn.addEventListener('click', () => finish(values));
            cancelBtn.addEventListener('click', () => finish(null));
            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish(null);
            });

            dialog.showModal();
        });
    }

    if (global.createModal) {
        global.createModal.completion = showCompletion;
    } else {
        console.warn(
            'create-modal-completion.js: window.createModal не найден — ' +
            'подключите этот файл после create-modal.js'
        );
    }
})(window);
