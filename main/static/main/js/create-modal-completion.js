/**
 * Модалка отметки о выполнении операции (window.createModal.completion).
 * Вынесена из create-modal.js: файл самодостаточный (свой dialog-shell
 * с той же разметкой), регистрирует себя на window.createModal —
 * поэтому подключается ПОСЛЕ create-modal.js.
 *
 * const values = await window.createModal.completion({
 *   operationLabel: '010 — Размагничивание',
 *   norm: 'Соотв',
 *   values: {},                       // предзаполнение из row.completion
 *   btkRequired: row.btk_required,    // false — блок БТК не рисуется вообще
 *   roleOptions, employeeOptions, btkEmployeeOptions, employeesByRole,
 * }); // объект values или null при «Отмена»
 *
 * Галочка не ставится без ФИО — контрол просто disabled, без алертов.
 * Все строки — три колонки равной ширины (сетка .modal--completion в CSS).
 * Ctrl/Cmd + Enter — подтвердить, Esc — отмена.
 */
(function (global) {
    'use strict';

    // БТК не требуется — отметки не просто скрываем, а обнуляем в ответе,
    // иначе в базе останутся старые btk_* и строка получит двойную галочку.
    const BTK_EMPTY = { btk_id: null, btk_date: null, btk_actual: '', btk_is_ok: false };

    // undefined/null — старое поведение (БТК обязателен): страховка для
    // ответов, где флага ещё нет. Явный false/0/'false' — БТК не нужен.
    function needsBtkFlag(value) {
        if (value === undefined || value === null) return true;
        return !(value === false || value === 0 || value === 'false' || value === '0');
    }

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
        return { dialog, body, actions, h2, cleanup };
    }

    function showCompletion({
        title              = 'Подтвердить выполнение',
        operationLabel     = '',
        norm               = '',
        values             = {},
        btkRequired        = true,
        roleOptions        = [],
        employeeOptions    = [],
        btkEmployeeOptions = [],
        employeesByRole    = {},
        submitText         = 'Подтвердить',
        cancelText         = 'Отмена',
    }) {
        return new Promise((resolve) => {
            const withBtk = needsBtkFlag(btkRequired);
            const width   = withBtk ? '860px' : '720px';
            const { dialog, body, actions, h2, cleanup } = createDialogShell(title, width);
            dialog.classList.add('modal--completion');
            dialog.style.width = `min(${width}, 94vw)`;

            // Работаем с копией: отмена не должна ничего испортить в строке
            const state = { ...(values || {}) };
            const today = new Date().toISOString().slice(0, 10);
            if (!state.executor_date) state.executor_date = today;
            if (!state.actual)        state.actual        = 'Соотв';
            if (withBtk) {
                if (!state.btk_date)   state.btk_date   = today;
                if (!state.btk_actual) state.btk_actual = 'Соотв';
            } else {
                Object.assign(state, BTK_EMPTY);
                const badge = document.createElement('span');
                badge.textContent = '';//'БТК не требуется';
                badge.style.cssText =
                    'margin-left:10px;font-size:.72em;font-weight:400;opacity:.65;white-space:nowrap;';
                h2.appendChild(badge);
            }

            const tickBoxes = [];
            let finished = false;

            function syncTicks() {
                tickBoxes.forEach((box) => {
                    box.disabled = !String(state[box._dependsKey] || '').trim();
                    // Галочка не живёт без ФИО — снимаем молча, без алертов
                    if (box.disabled && state[box.dataset.fieldKey]) {
                        state[box.dataset.fieldKey] = false;
                        box.checked = false;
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

            const makeDivider = () => {
                const divider = document.createElement('div');
                divider.className = 'form-divider';
                body.appendChild(divider);
                return divider;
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
                select.setAttribute('aria-label', key);
                fillSelect(select, options, state[key]);
                select.addEventListener('change', () => {
                    state[key] = select.value;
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
                input.value = state[key] || '';
                input.setAttribute('aria-label', key);
                input.addEventListener('input', () => { state[key] = input.value; });
                return input;
            };

            const makeText = (key) => {
                const input = document.createElement('input');
                input.type = 'text';
                input.className = 'form-control';
                input.dataset.fieldKey = key;
                input.value = state[key] || '';
                input.setAttribute('aria-label', key);
                input.addEventListener('input', () => { state[key] = input.value; });
                return input;
            };

            // Контрол «галочка» — общий из createForm, блокировка без ФИО — здесь
            const makeTick = (key, dependsKey) => {
                const box = global.createForm.createControl(
                    { key, type: 'tick' },
                    { allFields: [], values: state, sources: {}, isEditMode: true, container: body }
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
            makeDivider();

            // ФИО исполнителя зависит от выбранной роли (каскад):
            // роль из паспорта → ФИО этой роли; роль меняем — список пересобирается
            const roleOptionsFor = () => employeesByRole[state.responsible_role] || employeeOptions;
            const roleSelect = makeSelect('responsible_role', roleOptions);
            const execSelect = makeSelect('executor_id', roleOptionsFor());
            roleSelect.addEventListener('change', () => {
                state.executor_id = '';            // каскад: смена родителя сбрасывает потомка
                fillSelect(execSelect, roleOptionsFor(), '');
                syncTicks();                       // галочка молча снимется без ФИО
            });
            makeGroup('Исполнитель', roleSelect, execSelect, makeDate('executor_date'));

            // Страховка для старых данных: если сохранённый исполнитель не входит
            // в роль из паспорта — показываем всех, чтобы значение не потерялось
            if (state.executor_id
                && !roleOptionsFor().some(o => String(o.value) === String(state.executor_id))) {
                fillSelect(execSelect, employeeOptions, state.executor_id);
            }

            makeGroup('Норма / Получено',
                makeDisplay(norm),
                makeText('actual'),
                makeTick('is_ok', 'executor_id'));

            // --- БТК: только для операций, где он требуется по шаблону ---
            if (withBtk) {
                makeDivider();
                makeGroup('БТК',
                    makeDisplay('БТК', 'form-control-display--field'),
                    makeSelect('btk_id', btkEmployeeOptions),
                    makeDate('btk_date'));
                makeGroup('Норма / Получено',
                    makeDisplay(norm),
                    makeText('btk_actual'),
                    makeTick('btk_is_ok', 'btk_id'));
            }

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
                if (finished) return;
                finished = true;
                cleanup();
                resolve(result);
            };

            const submit = () => {
                if (!withBtk) Object.assign(state, BTK_EMPTY);
                finish({ ...state });
            };

            submitBtn.addEventListener('click', submit);
            cancelBtn.addEventListener('click', () => finish(null));
            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish(null);
            });
            dialog.addEventListener('keydown', (e) => {
                if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                    e.preventDefault();
                    submit();
                }
            });

            dialog.showModal();
            (state.executor_id ? submitBtn : execSelect).focus();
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