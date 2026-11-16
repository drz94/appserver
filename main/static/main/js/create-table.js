(function (global) {
    'use strict';

    // ---------- Вспомогательный контрол: input или авто-textarea ----------
    function createTextControl(row, col, isEditMode, onChange) {
        const isMultiline = col.type === 'textarea';
        const input = isMultiline
            ? document.createElement('textarea')
            : document.createElement('input');

        if (!isMultiline) input.type = 'text';
        input.disabled = !isEditMode;
        input.value = row[col.key] ?? '';

        if (isMultiline) {
            input.rows = 1;
            input.style.resize = 'none';
            input.style.overflow = 'hidden';
            const autoResize = () => {
                input.style.height = 'auto';
                input.style.height = input.scrollHeight + 'px';
            };
            input.addEventListener('input', (e) => {
                row[col.key] = e.target.value;
                autoResize();
                if (onChange) onChange(row, col);
            });
            setTimeout(autoResize, 0);
        } else {
            input.addEventListener('input', (e) => {
                row[col.key] = e.target.value;
                if (onChange) onChange(row, col);
            });
        }
        return input;
    }

    // ---------- Вспомогательный контрол: select с группировкой ----------
    function createGroupedSelect(row, col, idx, opts) {
        const { items, available, isEditMode, formatOption, onSelectChange } = opts;
        const select = document.createElement('select');
        select.disabled = !isEditMode;
        select.innerHTML = '<option value="">— Выберите —</option>';

        const selectedIds = items.map(r => String(r[col.key])).filter(Boolean);
        const grouped = {};

        (available || []).forEach(item => {
            if (selectedIds.includes(String(item.id)) && String(item.id) !== String(row[col.key])) {
                return;
            }
            const cat = item.category_display || 'Без категории';
            const sub = item.subcategory_display || 'Без подкатегории';
            if (!grouped[cat]) grouped[cat] = {};
            if (!grouped[cat][sub]) grouped[cat][sub] = [];
            grouped[cat][sub].push(item);
        });

        Object.entries(grouped).forEach(([catName, subcats]) => {
            const catGroup = document.createElement('optgroup');
            catGroup.label = catName;
            Object.entries(subcats).forEach(([subName, groupItems]) => {
                groupItems.forEach(item => {
                    const opt = document.createElement('option');
                    opt.value = item.id;
                    opt.textContent = formatOption
                        ? formatOption(item)
                        : (item.short_name ? `${item.short_name} [${item.designation}]` : item.designation);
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

    // ---------- Главная функция рендера таблицы ----------
    function render({
        container,
        columns,
        items,
        isEditMode = false,
        emptyText = 'Нет данных',
        defaultNewRow = {},
        availableOptions = [],
        formatOption = null,
        onSelectChange = null,
        renderCustomCell = null,
    }) {
        if (!container) return;
        container.innerHTML = '';

        const rerender = () => render({
            container, columns, items, isEditMode, emptyText,
            defaultNewRow, availableOptions, formatOption, onSelectChange, renderCustomCell,
        });

        const handleAdd = (idx) => {
            items.splice(idx + 1, 0, { ...defaultNewRow });
            rerender();
        };

        const handleDelete = (idx) => {
            items.splice(idx, 1);
            rerender();
        };

        // 1. Заглушка при пустом списке
        if (!items.length) {
            const emptyBox = document.createElement('div');
            emptyBox.className = 'data-table-empty';
            emptyBox.innerHTML = `<span>${emptyText}</span>`;

            if (isEditMode) {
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

        // 2. Построение таблицы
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

        const tbody = document.createElement('tbody');
        items.forEach((item, idx) => {
            const tr = document.createElement('tr');
            tr.tabIndex = 0;

            columns.forEach(col => {
                const td = document.createElement('td');
                let cellContent;

                if (renderCustomCell) {
                    cellContent = renderCustomCell(item, col, idx);
                }

                if (!cellContent) {
                    if (col.key === 'order' || col.type === 'order') {
                        cellContent = document.createTextNode(String(idx + 1));
                    } else if (col.type === 'select') {
                        cellContent = createGroupedSelect(item, col, idx, {
                            items,
                            available: availableOptions,
                            isEditMode,
                            formatOption,
                            onSelectChange,
                        });
                    } else if (col.type === 'text' || col.type === 'textarea') {
                        cellContent = createTextControl(item, col, isEditMode);
                    } else {
                        cellContent = document.createTextNode(item[col.key] || '—');
                    }
                }

                td.appendChild(cellContent);
                tr.appendChild(td);
            });

            // 3. Плавающие кнопки действий (+ / ×)
            if (isEditMode) {
                const lastTd = tr.lastElementChild;
                if (lastTd) {
                    const wrap = document.createElement('div');
                    wrap.className = 'table-row-actions-btn';
                    wrap.innerHTML = `
                        <button type="button" class="row-actions-btn row-actions-btn--add" title="Добавить">+</button>
                        <button type="button" class="row-actions-btn row-actions-btn--del" title="Удалить">×</button>
                    `;
                    wrap.querySelector('.row-actions-btn--add').addEventListener('click', () => handleAdd(idx));
                    wrap.querySelector('.row-actions-btn--del').addEventListener('click', () => handleDelete(idx));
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

/**
 * Универсальный рендерер таблиц по декларативной схеме колонок (window.createTable).
 *
 * Подключение: подключается в базовом layout.html ДО скриптов конкретных страниц.
 *
 * Поддерживаемые типы колонок (поле `type` в описании колонки):
 *   - 'order'    — автоматический порядковый номер строки (1, 2, 3...)
 *   - 'text'     — однострочное текстовое поле (<input type="text">)
 *   - 'textarea' — многострочное поле с авторасширением высоты (<textarea>)
 *   - 'select'   — выпадающий список с группировкой по category_display (<optgroup>)
 *                  и автоматическим скрытием уже выбранных в других строках элементов
 *   - 'readonly' — обычный текст без поля ввода (значение по умолчанию)
 *
 * Пример вызова:
 *   window.createTable.render({
 *       container:        document.getElementById('my-table-wrap'),
 *       columns:          [
 *           { key: 'order', title: '№', width: '7%', type: 'order' },
 *           { key: 'name',  title: 'Название', width: '50%', type: 'text' },
 *           { key: 'note',  title: 'Примечание', width: '43%', type: 'textarea' },
 *       ],
 *       items:            rowsArray,          // Мутируется напрямую при редактировании
 *       isEditMode:       true,               // Показывает кнопки + / × и разблокирует поля
 *       emptyText:        'Записей пока нет', // Текст заглушки при пустом массиве
 *       defaultNewRow:    { name: '', note: '' },
 *       availableOptions: [],                 // Массив объектов для колонок с type: 'select'
 *       formatOption:     (item) => item.title,
 *       onSelectChange:   (chosen, idx, tr) => { ... },
 *       renderCustomCell: (item, col, idx) => null, // Если вернуть DOM-узел, перекроет стандартный рендер
 *   });
 */