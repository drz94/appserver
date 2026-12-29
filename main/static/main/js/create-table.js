/**
 * Каркас таблиц данных (window.createTable).
 *
 * После разделения модулей:
 *   - фабрики ячеек живут в table-cell-controls.js (window.tableCellControls);
 *   - таблицы связей («состав»/«входимость») — в create-relations-table.js
 *     (window.createRelationsTable), там поддержка смешанных связей kind+id.
 *
 * Этот модуль отвечает за каркас: шапка, строки, добавление/удаление
 * с отменой по Ctrl+Z, объединение ячеек (rowspan) в режиме просмотра,
 * каскадная логика category/subcategory (legacy-режим cascadeRelations).
 */
(function (global) {
    'use strict';

    const C = () => global.tableCellControls;

    function buildDefaultRow(columns) {
        const row = {};
        (columns || []).forEach(col => {
            if (col.type !== 'order') {
                row[col.key] = col.default ?? '';
            }
        });
        return row;
    }


    // ---------- Инлайн-загрузка SVG-иконок статуса ----------
    // Файл тянется с сервера один раз и кешируется. Вставка инлайном
    // (не CSS-маской): штрих в файле — currentColor, цвет задаётся
    // через color контейнера (всегда accent темы), работает везде.
    const statusIconCache = {};

    function loadStatusIcon(src, holder) {
        if (!statusIconCache[src]) {
            statusIconCache[src] = fetch(src)
                .then((r) => (r.ok ? r.text() : ''))
                .catch(() => '');
        }
        statusIconCache[src].then((svgText) => {
            if (!svgText || !holder.isConnected) return;
            holder.innerHTML = svgText;
            const svg = holder.querySelector('svg');
            if (svg) {
                svg.removeAttribute('width');
                svg.removeAttribute('height');
                // Цвет — только из color контейнера (CSS), даже если
                // в файле остался захардкоженный stroke
                svg.querySelectorAll('[stroke]').forEach((el) => {
                    el.setAttribute('stroke', 'currentColor');
                });
            }
        });
    }

    // ---------- Расчёт rowSpan для объединения одинаковых ячеек по вертикали ----------
    function buildSpanMap(items, isEditMode, mergeByKey, mergeColumns) {
        const spanMap = {};
        if (isEditMode || !mergeByKey || !mergeColumns.length) return spanMap;

        let i = 0;
        while (i < items.length) {
            const val = String(items[i][mergeByKey] ?? '').trim();
            let count = 1;

            if (val) {
                while (
                    i + count < items.length &&
                    String(items[i + count][mergeByKey] ?? '').trim() === val
                ) {
                    count++;
                }
            }

            spanMap[i] = count;
            for (let k = 1; k < count; k++) {
                spanMap[i + k] = 0;
            }
            i += count;
        }
        return spanMap;
    }
    document.addEventListener('click', (e) => {
        const input = e.target.closest('.data-table input[type="date"]');
        if (!input || input.disabled || input.readOnly) return;
        if (typeof input.showPicker !== 'function') return; // старый браузер — ввод с клавиатуры
        try {
            input.showPicker();
        } catch (err) {
            /* пикер уже открыт или вызов вне жеста — молча игнорируем */
        }
    });
    // ---------- Глобальный слушатель Ctrl+Z для возврата удалённых строк ----------
    let activeUndoContext = null;

    document.addEventListener('keydown', (e) => {
        if (!activeUndoContext) return;

        const isUndo = (e.ctrlKey || e.metaKey) && !e.shiftKey && e.code === 'KeyZ';
        if (!isUndo) return;

        // Не перехватываем Ctrl+Z, если пользователь редактирует текст внутри поля ввода
        const tag = document.activeElement?.tagName;
        if (tag === 'INPUT' || tag === 'TEXTAREA') return;

        const { container, items, rerender } = activeUndoContext;
        const history = container._deletedHistory;
        if (!history || !history.length) return;

        e.preventDefault();
        const last = history.pop();
        const insertIdx = Math.min(last.index, items.length);
        items.splice(insertIdx, 0, last.row);
        rerender();
    });

    // ---------- Главная функция рендера таблицы ----------
    function render(options) {
    const {
        container,
        columns          = [],
        items            = [],
        isEditMode       = false,
        allowDuplicates  = false,
        readonly         = false,
        allowAddDelete   = true,
        cascadeRelations = false,
        emptyText        = 'Нет данных',
        defaultNewRow    = null,
        availableOptions = [],
        sources          = {},
        formatOption     = null,
        onSelectChange   = null,
        onFileLinkClick  = null,
        browseUrl        = null,
        onItemLinkClick  = null,
        renderCustomCell = null,
        mergeByKey       = null,
        mergeColumns     = [],
        completion       = null,
        completionTitle  = 'Подтвердить выполнение',
        completionMarks  = {
            singleIcon:  '/static/main/img/tick-one.svg',
            doubleIcon:  '/static/main/img/tick-double.svg',
            singleTitle: 'Выполнено: Исполнитель',
            doubleTitle: 'Выполнено: Исполнитель и БТК',
        },
    } = options;

        const effectiveEditMode = Boolean(isEditMode) && !Boolean(readonly);
        const canModifyRows     = effectiveEditMode && Boolean(allowAddDelete);

        if (!container) return;
        container.innerHTML = '';

        if (!canModifyRows) {
            container._deletedHistory = [];
            if (activeUndoContext?.container === container) {
                activeUndoContext = null;
            }
        } else {
            container._deletedHistory = container._deletedHistory || [];
        }

        const rerender    = () => render(options);
        const rowTemplate = defaultNewRow || buildDefaultRow(columns);

        const handleSelectChange = (row, idx, tr, changedColKey) => {
            if (cascadeRelations) {
                const subCol = columns.find(c => c.key === 'subcategory');

                if (changedColKey === 'category') {
                    // Сбросили категорию -> сбрасываем оба младших столбца
                    if (!row.category) {
                        items[idx] = { ...row, id: '', category: row.category || '', subcategory: '' };
                        rerender();
                    } else {
                        const subOpt = (subCol?.options || []).find(
                            o => String(o.value) === String(row.subcategory)
                        );
                        const nextSub = (row.subcategory && subOpt?.category === row.category)
                            ? row.subcategory
                            : '';
                        const keepItem = row.id
                            && row.category === String(row._chosenCategory || '')
                            && (!nextSub || nextSub === String(row._chosenSubcategory || ''));

                        items[idx] = keepItem
                            ? { ...row, subcategory: nextSub }
                            : { id: '', category: row.category, subcategory: nextSub };
                    }
                    rerender();
                } else if (changedColKey === 'subcategory') {
                    // Сбросили подкатегорию -> оставляем категорию, сбрасываем наименование
                    if (!row.subcategory) {
                        items[idx] = { ...row, id: '', category: row.category || '', subcategory: row.subcategory || '' };
                        rerender();
                    } else {
                        const subOpt = (subCol?.options || []).find(
                            o => String(o.value) === String(row.subcategory)
                        );
                        const nextCat = subOpt?.category || row.category || '';
                        const keepItem = row.id
                            && row.subcategory === String(row._chosenSubcategory || '');

                        items[idx] = keepItem
                            ? { ...row, category: nextCat }
                            : { id: '', category: nextCat, subcategory: row.subcategory };
                    }
                    rerender();
                } else {
                    // Выбрали объект в правом столбце
                    row._chosenCategory    = row.category || '';
                    row._chosenSubcategory = row.subcategory || '';
                    rerender();
                }
            }

            if (onSelectChange) {
                onSelectChange(row, idx, tr, changedColKey);
            }
        };

        const handleAdd = (idx) => {
            items.splice(idx + 1, 0, { ...rowTemplate });
            rerender();
        };

        const handleDelete = (idx) => {
            const [removed] = items.splice(idx, 1);
            if (removed) {
                container._deletedHistory.push({ index: idx, row: { ...removed } });
                activeUndoContext = { container, items, rerender };
            }
            rerender();
        };

        // 1. Заглушка при пустом списке
        if (!items.length) {
            const emptyBox = document.createElement('div');
            emptyBox.className = 'data-table-empty';
            emptyBox.innerHTML = `<span>${emptyText}</span>`;

            if (canModifyRows) {
                const addBtn = document.createElement('button');
                addBtn.type = 'button';
                addBtn.className = 'row-actions-btn row-actions-btn--add';
                addBtn.textContent = '+';
                addBtn.addEventListener('click', () => handleAdd(-1));
                emptyBox.appendChild(addBtn);
            }
            container.appendChild(emptyBox);
            return;
        }

        // 2. Каркас и шапка таблицы
        const table = document.createElement('table');
        table.className = 'data-table';
        // Таблица с отметками о выполнении: строки кликабельны, CSS ниже
        // пропускает клики сквозь disabled-контролы ячеек и подсвечивает рамку
        if (completion) table.classList.add('data-table--completable');
        // Режим редактирования — для hover-подкраски строк (data-table.css)
        if (effectiveEditMode) table.classList.add('data-table--edit');

        const thead = document.createElement('thead');
        const headTr = document.createElement('tr');
        columns.forEach(col => {
            const th = document.createElement('th');
            th.textContent = col.title;
            if (col.width) th.style.width = col.width;
            headTr.appendChild(th);
        });
        thead.appendChild(headTr);
        table.appendChild(thead);

        // 3. Тело таблицы
        const tbody = document.createElement('tbody');
        const spanMap = buildSpanMap(items, effectiveEditMode, mergeByKey, mergeColumns);
        const clearRowHighlight = () => {
            tbody.querySelectorAll('.is-row-hovered, .is-group-first, .is-group-last').forEach((r) => {
                r.classList.remove('is-row-hovered', 'is-group-first', 'is-group-last');
            });
        };

        const syncRowHighlight = (e) => {
            if (effectiveEditMode) return; // В режиме редактирования подсвечиваем только ячейки

            const tr = e.target.closest('tr');
            if (!tr || !tbody.contains(tr)) return;

            const groupId = tr.dataset.groupId;
            if (!groupId || tr.classList.contains('is-group-first') || tr.classList.contains('is-row-hovered')) {
                // Если уже подсвечена эта же группа — ничего не перерисовываем
                if (tbody.querySelector(`tr.is-row-hovered[data-group-id="${groupId}"]`)) return;
            }

            clearRowHighlight();

            const groupRows = Array.from(tbody.querySelectorAll(`tr[data-group-id="${groupId}"]`));
            if (!groupRows.length) return;

            groupRows.forEach((r) => r.classList.add('is-row-hovered'));
            groupRows[0].classList.add('is-group-first');
            groupRows[groupRows.length - 1].classList.add('is-group-last');
        };

        tbody.addEventListener('mouseover', syncRowHighlight);
        tbody.addEventListener('mouseleave', clearRowHighlight);
        items.forEach((item, idx) => {
            const tr = document.createElement('tr');
            tr.tabIndex = 0;
            let masterIdx = idx;
            if (spanMap[idx] === 0) {
                // Ищем вверху, где spanMap > 0
                for (let k = idx - 1; k >= 0; k--) {
                    if (spanMap[k] > 0) {
                        masterIdx = k;
                        break;
                    }
                }
            }
            tr.dataset.groupId = `group-${masterIdx}`;
            if (canModifyRows) {
                tr.addEventListener('focusin', () => {
                    activeUndoContext = { container, items, rerender };
                });
            }

            columns.forEach((col, colIdx) => {
                if (!effectiveEditMode && mergeColumns.includes(col.key) && spanMap[idx] === 0) {
                    return;
                }

                const td = document.createElement('td');

                if (colIdx === 0) {
                    td.classList.add('col-first');
                }

                if (!effectiveEditMode && mergeColumns.includes(col.key) && spanMap[idx]) {
                    td.rowSpan = spanMap[idx];
                    td.style.verticalAlign = 'middle';
                }

                const cellEditMode = effectiveEditMode
                    && !Boolean(col.readonly)
                    && col.type !== 'readonly';

                if (!effectiveEditMode) {
                    td.classList.add('cell-disabled');
                }

                let cellContent = renderCustomCell ? renderCustomCell(item, col, idx) : null;

                if (!cellContent) {
                    if (col.type === 'order') {
                        cellContent = C().createSpan(String(idx + 1));
                    } else if (col.type === 'select') {
                        cellContent = Array.isArray(col.options)
                            ? C().simpleSelect(item, col, idx, cellEditMode, handleSelectChange, sources)
                            : C().groupedSelect(item, col, idx, {
                                items,
                                available: availableOptions,
                                isEditMode: cellEditMode,
                                formatOption,
                                onSelectChange: handleSelectChange,
                                onItemLinkClick,
                                sources,
                                allowDuplicates,
                            });
                    } else if (col.type === 'filedialog') {
                        cellContent = C().fileDialog(item, col, idx, {
                            columns,
                            isEditMode: cellEditMode,
                            browseUrl,
                            onFileLinkClick,
                        });
                    } else if (col.type === 'text' || col.type === 'textarea' || col.type === 'readonly') {
                        cellContent = C().text(item, col, cellEditMode);
                    } else if (col.type === 'date') {
                        cellContent = C().date(item, col, cellEditMode);
                    } else if (col.type === 'checkbox') {
                        cellContent = C().checkbox(item, col, cellEditMode);
                    } else {
                        cellContent = C().createSpan(item[col.key] || '—');
                    }
                }

                td.appendChild(cellContent);
                tr.appendChild(td);
            });

            // 4b. Строка целиком кликабельна для отметки о выполнении
            // (ui.completion). Клики по контролам внутри ячеек игнорируем.
            if (completion && item && item.id) {
                tr.classList.add('row-clickable');
                tr.title = completionTitle;
                tr.addEventListener('click', (e) => {
                    if (e.target.closest('input, select, textarea, button, a')) return;
                    completion(item);
                });
                tr.addEventListener('keydown', (e) => {
                    if (e.key !== 'Enter' || e.target !== tr) return;
                    completion(item);
                });

                // Иконка состояния выполнения в углу строки (слот table-row-right):
                // обе отметки — двойная галочка, только исполнитель — одинарная,
                // ничего нет — контейнер скрыт. Клик всплывает на строку.
                const lastTd = tr.lastElementChild;
                if (lastTd && completionMarks) {
                    const comp    = item.completion || {};
                    const hasExec = Boolean(comp.is_ok);
                    const hasBtk  = Boolean(comp.btk_is_ok);
                    const state   = hasExec && hasBtk ? 'double' : hasExec ? 'single' : 'none';

                    const holder = document.createElement('div');
                    holder.className = 'table-row-right'
                        + (state === 'none' ? ' table-row-right--hover' : '');

                    if (state !== 'none') {
                        // SVG из файла вставляется инлайн (см. loadStatusIcon):
                        // штрих currentColor, цвет — из color контейнера
                        // (всегда var(--accent-color), см. .row-status-icon)
                        const icon = document.createElement('span');
                        icon.className = 'row-status-icon';
                        icon.title = state === 'double' ? completionMarks.doubleTitle : completionMarks.singleTitle;
                        holder.appendChild(icon);
                        loadStatusIcon(
                            state === 'double' ? completionMarks.doubleIcon : completionMarks.singleIcon,
                            icon
                        );
                    } else {
                        // Отметок ещё нет — при наведении показываем двойную
                        // галочку-подсказку «поставь меня» (белую, см. CSS).
                        // Видимость — через table-row-right--hover,
                        // клик всплывает на строку и открывает модалку.
                        const hint = document.createElement('span');
                        hint.className = 'row-status-icon row-status-icon--hint';
                        hint.title = completionMarks.doubleTitle;
                        holder.appendChild(hint);
                        loadStatusIcon(completionMarks.doubleIcon, hint);
                    }
                    lastTd.appendChild(holder);
                }
            }

            // 4. Плавающие кнопки действий (+ / ×)
            if (canModifyRows) {
                const lastTd = tr.lastElementChild;
                if (lastTd) {
                    const wrap = document.createElement('div');
                    wrap.className = 'table-row-right table-row-right--hover';
                    wrap.innerHTML = `
                        <button type="button" class="row-actions-btn row-actions-btn--add" title="Добавить">+</button>
                        <button type="button" class="row-actions-btn row-actions-btn--del" title="Удалить (Ctrl+Z — вернуть)">×</button>
                    `;
                    wrap.querySelector('.row-actions-btn--add')
                        .addEventListener('click', () => handleAdd(idx));
                    wrap.querySelector('.row-actions-btn--del')
                        .addEventListener('click', () => handleDelete(idx));
                    lastTd.appendChild(wrap);
                }
            }

            tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        container.appendChild(table);

    }

    global.createTable = { render };
})(window);
