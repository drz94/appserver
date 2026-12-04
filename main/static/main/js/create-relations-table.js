/**
 * Таблица связей «Состав» / «Входимость» (window.createRelationsTable).
 *
 * Специализированный рендерер для связей изделий, вынесенный из create-table.js.
 * Ключевые возможности:
 *   - смешанный состав: строка ссылается на компонент ИЛИ прибор
 *     (поле kind: 'component' | 'device', значение селекта — "kind:id",
 *     поэтому совпадающие id разных сущностей не конфликтуют);
 *   - встроенный каскад категория → подкатегория → наименование;
 *   - дополнительные колонки (extra_columns со стороны бэка):
 *     количество (integer), статус (select) и т.п.;
 *   - добавление/удаление строк с отменой по Ctrl+Z;
 *   - в режиме просмотра наименование — ссылка перехода (onItemLinkClick).
 *
 * Контракт схемы (собирается на бэке, см. composition_relation_schema):
 *   columns: [
 *     { key: 'category',    title: 'Категория',    type: 'select',
 *       options: [{value, label}] },
 *     { key: 'subcategory', title: 'Подкатегория', type: 'select',
 *       options: [{value, label, category}] },   // category — код родителя
 *     { key: 'id',          title: 'Наименование', type: 'item' },
 *     ...доп. колонки: { key, title, type: 'integer'|'select'|'text', options?, default?, min? }
 *   ]
 *
 * Строка данных: { kind, id, category, subcategory, ...доп. ключи }.
 * availableOptions: [{ kind, id, category, subcategory,
 *                      category_display, subcategory_display, label? }]
 */
(function (global) {
    'use strict';

    const KIND_LABELS = { component: 'Компонент', device: 'Прибор' };

    function compositeValue(kind, id) {
        return `${kind || ''}:${id || ''}`;
    }

    function optionLabel(item) {
        if (item.label) return item.label;
        if (item.short_name) {
            return item.designation ? `${item.short_name} [${item.designation}]` : item.short_name;
        }
        return item.designation || '—';
    }

    function displayFor(col, row) {
        const val = row[col.key];
        if (val === undefined || val === null || val === '') return '—';
        const found = (col.options || []).find(o => String(o.value ?? o) === String(val));
        return found ? String(found.label ?? found) : String(val);
    }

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

            if (count > 1) {
                spanMap[i] = count;
                for (let k = 1; k < count; k++) spanMap[i + k] = 0;
            }
            i += count;
        }
        return spanMap;
    }

    // ---------- Ячейка «Наименование» ----------
    function buildItemCell(row, col, idx, ctx) {
        const { items, availableOptions, isEditMode, allowDuplicates,
                onItemLinkClick, rerender } = ctx;

        // Режим просмотра: ссылка на связанный объект
        if (!isEditMode) {
            const text = row.label || '';
            const fallback = row.short_name
                ? `${row.short_name}${row.designation ? ` [${row.designation}]` : ''}`
                : (row.designation || '');

            if (onItemLinkClick && row.id && row.kind) {
                const link = document.createElement('a');
                link.href = '#';
                link.className = 'table-item-link';
                link.title = 'Перейти';
                link.textContent = text || fallback || '—';
                link.addEventListener('click', (e) => {
                    e.preventDefault();
                    onItemLinkClick(row, idx);
                });
                return link;
            }
            const span = document.createElement('span');
            span.textContent = text || fallback || '—';
            return span;
        }

        // Режим редактирования: select, отфильтрованный по категории/подкатегории строки
        const select = document.createElement('select');
        select.innerHTML = '<option value="">— Выберите —</option>';

        const parentsFilled = Boolean(row.category) && Boolean(row.subcategory);
        select.disabled = !parentsFilled;

        if (parentsFilled) {
            const chosenElsewhere = new Set(
                items
                    .filter((r, i) => i !== idx && r.id && r.kind)
                    .map(r => compositeValue(r.kind, r.id))
            );

            availableOptions
                .filter(o => o.category === row.category && o.subcategory === row.subcategory)
                .forEach(o => {
                    const val = compositeValue(o.kind, o.id);
                    const isCurrent = val === compositeValue(row.kind, row.id);
                    if (!allowDuplicates && chosenElsewhere.has(val) && !isCurrent) return;

                    const opt = document.createElement('option');
                    opt.value = val;
                    opt.textContent = optionLabel(o);
                    if (isCurrent) opt.selected = true;
                    select.appendChild(opt);
                });
        }

        select.addEventListener('change', async (e) => {
            const applyChosen = (chosen) => {
                items[idx] = {
                    ...row,
                    kind:                chosen.kind,
                    id:                  chosen.id,
                    category:            chosen.category,
                    subcategory:         chosen.subcategory,
                    category_display:    chosen.category_display,
                    subcategory_display: chosen.subcategory_display,
                    label:               optionLabel(chosen),
                };
            };
            const chosen = availableOptions.find(o => compositeValue(o.kind, o.id) === e.target.value);
            if (chosen) {
                applyChosen(chosen);
            } else {
                items[idx] = { ...row, kind: '', id: '', label: '' };
            }
            rerender();
        });

        return select;
    }

    // ---------- Ячейки категории и подкатегории ----------
    function buildCascadeCell(row, col, idx, ctx) {
        const { items, isEditMode, rerender } = ctx;

        if (!isEditMode) {
            const span = document.createElement('span');
            span.textContent = row[`${col.key}_display`] || displayFor(col, row);
            return span;
        }

        const select = document.createElement('select');
        select.innerHTML = '<option value="">— Выберите —</option>';

        let options = col.options || [];
        if (col.key === 'subcategory') {
            select.disabled = !row.category;
            options = options.filter(o => !o.category || o.category === row.category);
        }

        options.forEach(o => {
            const opt = document.createElement('option');
            opt.value = o.value;
            opt.textContent = o.label;
            if (String(o.value) === String(row[col.key] ?? '')) opt.selected = true;
            select.appendChild(opt);
        });

        select.addEventListener('change', (e) => {
            const val = e.target.value;
            if (col.key === 'category') {
                // Смена категории сбрасывает подкатегорию и наименование
                const label = (col.options || []).find(o => String(o.value) === val)?.label || '';
                items[idx] = {
                    ...row,
                    category: val, category_display: label,
                    subcategory: '', subcategory_display: '',
                    kind: '', id: '', label: '',
                };
            } else {
                // Смена подкатегории сбрасывает только наименование
                const label = options.find(o => String(o.value) === val)?.label || '';
                items[idx] = {
                    ...row,
                    subcategory: val, subcategory_display: label,
                    kind: '', id: '', label: '',
                };
            }
            rerender();
        });

        return select;
    }

    // ---------- Дополнительные колонки (количество, статус, ...) ----------
    function buildExtraCell(row, col, ctx) {
        const { isEditMode } = ctx;
        const val = row[col.key] ?? col.default ?? '';

        // Целочисленная колонка — степпер ‹ ›; в режиме просмотра стрелки скрыты
        if (col.type === 'integer') {
            return global.tableCellControls.intStepper(
                () => val,
                (n) => { row[col.key] = n; },
                {
                    min:      col.min !== undefined ? col.min : null,
                    max:      col.max !== undefined ? col.max : null,
                    disabled: !isEditMode,
                }
            );
        }

        if (!isEditMode) {
            const span = document.createElement('span');
            span.textContent = displayFor(col, { ...row, [col.key]: val });
            return span;
        }

        if (col.type === 'select') {
            const select = document.createElement('select');
            (col.options || []).forEach(o => {
                const opt = document.createElement('option');
                opt.value = o.value ?? o;
                opt.textContent = o.label ?? o;
                if (String(opt.value) === String(val)) opt.selected = true;
                select.appendChild(opt);
            });
            select.addEventListener('change', (e) => { row[col.key] = e.target.value; });
            return select;
        }

        const input = document.createElement('input');
        input.type = 'text';
        input.value = val;
        input.addEventListener('input', (e) => { row[col.key] = e.target.value; });
        return input;
    }

    // ---------- Ctrl+Z: возврат удалённых строк ----------
    let activeUndoContext = null;

    document.addEventListener('keydown', (e) => {
        if (!activeUndoContext) return;

        const isUndo = (e.ctrlKey || e.metaKey) && !e.shiftKey && e.code === 'KeyZ';
        if (!isUndo) return;

        const tag = document.activeElement?.tagName;
        if (tag === 'INPUT' || tag === 'TEXTAREA') return;

        const { container, items, rerender } = activeUndoContext;
        const history = container._relationsDeletedHistory;
        if (!history || !history.length) return;

        e.preventDefault();
        const last = history.pop();
        items.splice(Math.min(last.index, items.length), 0, last.row);
        rerender();
    });

    // ---------- Главная функция ----------
    function render(options) {
        const {
            container,
            columns          = [],
            items            = [],
            availableOptions = [],
            isEditMode       = false,
            readonly         = false,
            allowAddDelete   = true,
            allowDuplicates  = false,
            emptyText        = 'Нет данных',
            mergeByKey       = '',
            mergeColumns     = [],
            defaultNewRow    = null,
            onItemLinkClick  = null,
            kindLabels       = KIND_LABELS,
        } = options;

        const effectiveEditMode = Boolean(isEditMode) && !Boolean(readonly);
        const canModifyRows     = effectiveEditMode && Boolean(allowAddDelete);

        if (!container) return;
        container.innerHTML = '';

        if (!canModifyRows) {
            container._relationsDeletedHistory = [];
            if (activeUndoContext?.container === container) activeUndoContext = null;
        } else {
            container._relationsDeletedHistory = container._relationsDeletedHistory || [];
        }

        const rerender = () => render(options);
        const rowTemplate = defaultNewRow || { kind: '', id: '', category: '', subcategory: '' };

        const ctx = {
            items, availableOptions, allowDuplicates, kindLabels,
            isEditMode: effectiveEditMode, onItemLinkClick, rerender,
        };

        const handleAdd = (idx) => {
            items.splice(idx + 1, 0, { ...rowTemplate });
            rerender();
        };

        const handleDelete = (idx) => {
            const [removed] = items.splice(idx, 1);
            if (removed) {
                container._relationsDeletedHistory.push({ index: idx, row: { ...removed } });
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

        // 2. Каркас и шапка
        const table = document.createElement('table');
        table.className = 'data-table';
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

        // 3. Тело
        const tbody = document.createElement('tbody');
        const spanMap = buildSpanMap(items, effectiveEditMode, mergeByKey, mergeColumns);
		const syncRowHighlight = (e) => {
			const tr = e.target.closest('tr');
			const firstTd = tr?.firstElementChild;
			if (!firstTd) return;

			// Верхняя строка группы rowSpan: ограничиваем высоту полосы высотой самой строки
			if (firstTd.rowSpan > 1) {
				tr.style.setProperty('--row-h', `${tr.offsetHeight}px`);
			} else {
				tr.style.removeProperty('--row-h');
			}

			// Нижние строки группы rowSpan: сдвигаем полосу влево до края таблицы
			if (firstTd.offsetLeft > 0) {
				tr.style.setProperty('--row-left', `${-firstTd.offsetLeft}px`);
			} else {
				tr.style.removeProperty('--row-left');
			}
		};
		tbody.addEventListener('mouseover', syncRowHighlight);
		tbody.addEventListener('focusin', syncRowHighlight);
        items.forEach((row, idx) => {
            const tr = document.createElement('tr');
            tr.tabIndex = 0;

            if (canModifyRows) {
                tr.addEventListener('focusin', () => {
                    activeUndoContext = { container, items, rerender };
                });
            }

            columns.forEach((col, colIdx) => {
                // Ячейка поглощена объединением (rowspan начался выше)
                if (!effectiveEditMode && mergeColumns.includes(col.key) && spanMap[idx] === 0) {
                    return;
                }

                const td = document.createElement('td');
                if (colIdx === 0) td.classList.add('col-first');
                if (!effectiveEditMode) td.classList.add('cell-disabled');

                if (!effectiveEditMode && mergeColumns.includes(col.key) && spanMap[idx]) {
                    td.rowSpan = spanMap[idx];
                    td.style.verticalAlign = 'middle';
                }

                let cellContent;
                if (col.type === 'order') {
                    // Порядковый номер строки (виртуальная колонка)
                    const span = document.createElement('span');
                    span.textContent = String(idx + 1);
                    cellContent = span;
                } else if (col.type === 'item' || col.key === 'id') {
                    cellContent = buildItemCell(row, col, idx, ctx);
                } else if (col.key === 'category' || col.key === 'subcategory') {
                    cellContent = buildCascadeCell(row, col, idx, ctx);
                } else {
                    cellContent = buildExtraCell(row, col, ctx);
                }

                td.appendChild(cellContent);
                tr.appendChild(td);
            });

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

    global.createRelationsTable = { render };
})(window);
