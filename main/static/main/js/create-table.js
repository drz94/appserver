(function (global) {
    'use strict';

    // ---------- Вспомогательный текстовый узел (обёрнутый в <span>) ----------
    function createSpan(text) {
        const span = document.createElement('span');
        span.textContent = text;
        return span;
    }

    function normalizeOption(opt) {
        if (opt !== null && typeof opt === 'object') {
            return { value: String(opt.value), label: String(opt.label) };
        }
        return { value: String(opt), label: String(opt) };
    }

    function buildDefaultRow(columns) {
        const row = {};
        (columns || []).forEach(col => {
            if (col.type !== 'order') {
                row[col.key] = col.default ?? '';
            }
        });
        return row;
    }

    // ---------- Контрол: однострочный input или авторасширяемый textarea ----------
    function createTextControl(row, col, isEditMode, onChange) {
        const isMultiline = col.type === 'textarea' || col.type === 'readonly';
        const input = document.createElement(isMultiline ? 'textarea' : 'input');

        if (!isMultiline) input.type = 'text';
        if (col.maxLength) input.maxLength = col.maxLength;
        input.disabled = !isEditMode || col.type === 'readonly' || Boolean(col.readonly);
        input.value = row[col.key] ?? '';

        if (isMultiline) {
            input.rows = 1;
            input.style.resize = 'none';
            input.style.overflow = 'hidden';

            const autoResize = () => {
                input.style.height = 'auto';
                if (input.scrollHeight > 0) {
                    input.style.height = input.scrollHeight + 'px';
                }
            };

            input.addEventListener('input', (e) => {
                row[col.key] = e.target.value;
                autoResize();
                if (onChange) onChange(row, col);
            });

            requestAnimationFrame(autoResize);
        } else {
            input.addEventListener('input', (e) => {
                row[col.key] = e.target.value;
                if (onChange) onChange(row, col);
            });
        }

        return input;
    }

    // ---------- Контрол: простой select из массива (col.options) ----------
    function createSimpleSelect(item, col, isEditMode) {
        const currentVal = item[col.key] ?? '';
        const options = (col.options || []).map(normalizeOption);

        if (!isEditMode) {
            const found = options.find(o => o.value === String(currentVal));
            return createSpan(found ? found.label : (currentVal || '—'));
        }

        const select = document.createElement('select');
        select.innerHTML = '<option value="">— Выберите —</option>';

        options.forEach(opt => {
            const option = document.createElement('option');
            option.value = opt.value;
            option.textContent = opt.label;
            if (opt.value === String(currentVal)) option.selected = true;
            select.appendChild(option);
        });

        select.addEventListener('change', (e) => {
            item[col.key] = e.target.value;
        });

        return select;
    }

    // ---------- Контрол: filedialog ----------
    function createFileDialogControl(row, col, idx, opts) {
        const { columns = [], isEditMode, browseUrl, onFileLinkClick } = opts;
        const currentVal = row[col.key] ?? '';

        if (!isEditMode) {
            if (!currentVal) return createSpan('—');

            if (onFileLinkClick) {
                const link = document.createElement('a');
                link.href = '#';
                link.className = 'table-item-link filedialog-link';
                link.title = 'Открыть файл';
                link.textContent = currentVal;
                link.addEventListener('click', (e) => {
                    e.preventDefault();
                    onFileLinkClick(row, idx);
                });
                return link;
            }
            return createSpan(currentVal);
        }

        const resolveDialogTitle = () => {
            if (col.dialogTitle) return col.dialogTitle;

            const typeCol = col.titleFromKey
                ? columns.find(c => c.key === col.titleFromKey)
                : columns.find(c => c.type === 'select' && Array.isArray(c.options));

            if (typeCol && row[typeCol.key]) {
                const found = typeCol.options
                    .map(normalizeOption)
                    .find(o => o.value === String(row[typeCol.key]));
                if (found && found.label) {
                    return `Выберите: ${found.label}`;
                }
            }

            return `Выберите: ${col.title}`;
        };

        const wrap = document.createElement('div');
        wrap.className = 'filedialog-wrap';

        const textarea = document.createElement('textarea');
        textarea.className = 'filedialog-input';
        textarea.rows = 1;
        textarea.readOnly = true;
        textarea.placeholder = 'Выберите файл...';
        textarea.value = currentVal;

        const autoResize = () => {
            textarea.style.height = 'auto';
            if (textarea.scrollHeight > 0) {
                textarea.style.height = textarea.scrollHeight + 'px';
            }
        };
        requestAnimationFrame(autoResize);

        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'filedialog-btn';
        btn.title = 'Обзор';
        btn.innerHTML = `<img src="${col.iconUrl || '/static/main/img/folder.svg'}" alt="Обзор">`;

        const openPicker = async () => {
            const url = col.browseUrl || browseUrl;
            if (!url || !global.createModal?.fileBrowser) return;

            const chosen = await global.createModal.fileBrowser({
                browseUrl:   url,
                initialPath: row[col.key] || '',
                title:       resolveDialogTitle(),
                extensions:  col.extensions || null,
            });

            if (chosen) {
                row[col.key] = chosen;
                textarea.value = chosen;
                autoResize();
            }
        };

        textarea.addEventListener('click', openPicker);
        btn.addEventListener('click', openPicker);

        wrap.append(textarea, btn);
        return wrap;
    }

    // ---------- Контрол: сгруппированный select объектов или ссылка при просмотре ----------
    function createGroupedSelect(row, col, idx, opts) {
        const {
            items, available, isEditMode,
            formatOption, onSelectChange, onItemLinkClick,
        } = opts;

        if (!isEditMode && onItemLinkClick && row[col.key]) {
            const link = document.createElement('a');
            link.href = '#';
            link.className = 'table-item-link';
            link.title = 'Перейти';
            link.textContent = formatOption
                ? formatOption(row)
                : (row.short_name
                    ? `${row.short_name} [${row.designation}]`
                    : (row.designation || '—'));

            link.addEventListener('click', (e) => {
                e.preventDefault();
                onItemLinkClick(row, idx);
            });
            return link;
        }

        const select = document.createElement('select');
        select.disabled = !isEditMode;
        select.innerHTML = '<option value="">— Выберите —</option>';

        const selectedIds = new Set(items.map(r => String(r[col.key])).filter(Boolean));
        const grouped = {};

        (available || []).forEach(item => {
            const idStr = String(item.id);
            if (selectedIds.has(idStr) && idStr !== String(row[col.key])) return;

            const cat = item.category_display    || 'Без категории';
            const sub = item.subcategory_display || 'Без подкатегории';
            grouped[cat]      = grouped[cat]      || {};
            grouped[cat][sub] = grouped[cat][sub] || [];
            grouped[cat][sub].push(item);
        });

        Object.entries(grouped).forEach(([catName, subcats]) => {
            const catGroup = document.createElement('optgroup');
            catGroup.label = catName;

            Object.values(subcats).forEach(groupItems => {
                groupItems.forEach(item => {
                    const opt = document.createElement('option');
                    opt.value = item.id;
                    opt.textContent = formatOption
                        ? formatOption(item)
                        : (item.short_name
                            ? `${item.short_name} [${item.designation}]`
                            : item.designation);
                    if (String(item.id) === String(row[col.key])) opt.selected = true;
                    catGroup.appendChild(opt);
                });
            });

            select.appendChild(catGroup);
        });

        select.addEventListener('change', (e) => {
            const chosen = (available || []).find(x => String(x.id) === e.target.value);
            items[idx] = chosen ? { ...chosen } : { [col.key]: '' };
            if (onSelectChange) {
                onSelectChange(chosen, idx, select.closest('tr'));
            }
        });

        return select;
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
            readonly         = false,
            allowAddDelete   = true,
            emptyText        = 'Нет данных',
            defaultNewRow    = null,
            availableOptions = [],
            formatOption     = null,
            onSelectChange   = null,
            onFileLinkClick  = null,
            browseUrl        = null,
            onItemLinkClick  = null,
            renderCustomCell = null,
            mergeByKey       = null,
            mergeColumns     = [],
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

        items.forEach((item, idx) => {
            const tr = document.createElement('tr');
            tr.tabIndex = 0;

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

                const cellEditMode = effectiveEditMode && !Boolean(col.readonly) && col.type !== 'readonly';

                if (!effectiveEditMode) {
                    td.classList.add('cell-disabled');
                }
                let cellContent = renderCustomCell ? renderCustomCell(item, col, idx) : null;

                if (!cellContent) {
                    if (col.type === 'order') {
                        cellContent = createSpan(String(idx + 1));
                    } else if (col.type === 'select') {
                        cellContent = Array.isArray(col.options)
                            ? createSimpleSelect(item, col, cellEditMode)
                            : createGroupedSelect(item, col, idx, {
                                items,
                                available: availableOptions,
                                isEditMode: cellEditMode,
                                formatOption,
                                onSelectChange,
                                onItemLinkClick,
                            });
                    } else if (col.type === 'filedialog') {
                        cellContent = createFileDialogControl(item, col, idx, {
                            columns,
                            isEditMode: cellEditMode,
                            browseUrl,
                            onFileLinkClick,
                        });
                    } else if (col.type === 'text' || col.type === 'textarea' || col.type === 'readonly') {
                        cellContent = createTextControl(item, col, cellEditMode);
                    } else if (col.type === 'checkbox') {
                        const checkbox = document.createElement('input');
                        checkbox.type = 'checkbox';
                        checkbox.disabled = !cellEditMode;
                        checkbox.checked = Boolean(item[col.key]);
                        checkbox.addEventListener('change', (e) => {
                            item[col.key] = e.target.checked;
                        });
                        cellContent = checkbox;
                    } else {
                        cellContent = createSpan(item[col.key] || '—');
                    }
                }

                td.appendChild(cellContent);
                tr.appendChild(td);
            });

            // 4. Плавающие кнопки действий (+ / ×)
            if (canModifyRows) {
                const lastTd = tr.lastElementChild;
                if (lastTd) {
                    const wrap = document.createElement('div');
                    wrap.className = 'table-row-actions-btn';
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