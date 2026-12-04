/**
 * Фабрики ячеек таблиц (window.tableCellControls).
 * Вынесено из create-table.js: createTable отвечает за каркас таблицы
 * (строки, добавление/удаление, объединение ячеек), а этот модуль —
 * за то, ЧТО нарисовано внутри ячейки.
 *
 * Состав:
 *   - createSpan / normalizeOption / getFilterKeys — общие мелочи;
 *   - text          — input / авторасширяемый textarea;
 *   - simpleSelect  — select по col.options (с каскадной фильтрацией);
 *   - groupedSelect — select объектов из availableOptions (связи, категории);
 *   - fileDialog    — выбор файла через createModal.fileBrowser;
 *   - checkbox      — чекбокс;
 *   - date        — дата (ISO внутри, ДД.ММ.ГГГГ в просмотре);
 *   - intStepper  — целочисленный степпер ‹ 99 › (только стрелки, без ручного ввода).
 */
(function (global) {
    'use strict';

    // Белый список типов файлов для всех диалогов выбора файла (одна точка на проект).
    // html/pdf + таблицы и документы Word/OpenOffice. Править только здесь.
    const ALLOWED_FILE_EXTENSIONS = ['.html', '.htm', '.pdf',
                                     '.xls', '.xlsx', '.xlsm', '.csv', '.ods',
                                     '.doc', '.docx', '.odt'];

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

    // ---------- Проверка фильтрации по одному или нескольким столбцам строки ----------
    function getFilterKeys(col) {
        if (Array.isArray(col.filterByKeys)) return col.filterByKeys;
        if (col.filterByKey)                return [col.filterByKey];
        return [];
    }

    function matchesRowFilters(item, row, col) {
        const keys = getFilterKeys(col);

        for (const k of keys) {
            const filterVal = String(row[k] ?? '').trim();
            if (filterVal && String(item[k] ?? '') !== filterVal) {
                return false;
            }
        }
        return true;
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

    // ---------- Контрол: простой select по col.options ----------
    function createSimpleSelect(item, col, idx, isEditMode, onSelectChange, sources = {}) {
        const currentVal = item[col.key] ?? '';
        const rawOptions = col.options || [];
        const allOptions = rawOptions.map(opt => ({
            ...normalizeOption(opt),
            raw: opt,
        }));

        if (!isEditMode) {
            const found = allOptions.find(o => o.value === String(currentVal));
            return createSpan(found ? found.label : (currentVal || '—'));
        }

        const parentKeys = Array.isArray(col.requireParentKeys) ? col.requireParentKeys : [];
        const parentsFilled = global.cascadeHelper.isParentReady(parentKeys, item);

        let visibleOptions = global.cascadeHelper
            .filterOptions(parentKeys, {
                options: rawOptions,
                source_map: col.source_map || null,
                filterByKeys: getFilterKeys(col),
            }, item, sources)
            .map(raw => ({
                ...normalizeOption(raw),
                raw,
            }));

        // Сохраняем старое поведение: текущее значение не пропадает,
        // даже если оно больше не проходит фильтр.
        const currentNorm = normalizeOption(currentVal);
        if (String(currentVal) && !visibleOptions.some(o => o.value === currentNorm.value)) {
            const currentRaw = rawOptions.find(o => normalizeOption(o).value === currentNorm.value);
            if (currentRaw) {
                visibleOptions = [
                    { ...normalizeOption(currentRaw), raw: currentRaw },
                    ...visibleOptions,
                ];
            }
        }

        const select = document.createElement('select');
        select.disabled = !isEditMode || !parentsFilled;
        select.innerHTML = '<option value="">— Выберите —</option>';

        visibleOptions.forEach(opt => {
            const option = document.createElement('option');
            option.value = opt.value;
            option.textContent = opt.label;
            if (opt.value === String(currentVal)) option.selected = true;
            select.appendChild(option);
        });

        select.addEventListener('change', (e) => {
            item[col.key] = e.target.value;
            if (onSelectChange) {
                onSelectChange(item, idx, select.closest('tr'), col.key);
            }
        });

        return select;
    }

    // ---------- Контрол: select объектов из справочника (связи) ----------
    function createGroupedSelect(row, col, idx, opts) {
        const {
            items, available, isEditMode, allowDuplicates = false,
            formatOption, onSelectChange, onItemLinkClick, sources = {},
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

        const parentKeys = Array.isArray(col.requireParentKeys) ? col.requireParentKeys : [];
        const parentsFilled = global.cascadeHelper.isParentReady(parentKeys, row);

        const filteredAvailable = parentsFilled
            ? global.cascadeHelper.filterOptions(parentKeys, {
                options: available || [],
                filterByKeys: getFilterKeys(col),
            }, row, sources)
            : [];

        const select = document.createElement('select');
        select.disabled = !isEditMode || !parentsFilled;
        select.innerHTML = '<option value="">— Выберите —</option>';

        if (parentsFilled) {
            const selectedIds = new Set(items.map(r => String(r[col.key])).filter(Boolean));
            const grouped = {};

            filteredAvailable.forEach(item => {
                const idStr = String(item.id);
                if (!allowDuplicates && selectedIds.has(idStr) && idStr !== String(row[col.key])) return;

                const cat = item.category_display    || 'Без категории';
                const sub = item.subcategory_display || 'Без подкатегории';
                grouped[cat]      = grouped[cat]      || {};
                grouped[cat][sub] = grouped[cat][sub] || [];
                grouped[cat][sub].push(item);
            });

            Object.entries(grouped).forEach(([catName, subcats]) => {
                Object.entries(subcats).forEach(([subName, groupItems]) => {
                    const catGroup = document.createElement('optgroup');
                    catGroup.label = (subName && subName !== 'Без подкатегории')
                        ? `${catName} — ${subName}`
                        : catName;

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

                    select.appendChild(catGroup);
                });
            });
        }

        select.addEventListener('change', (e) => {
            const chosen = (available || []).find(x => String(x.id) === e.target.value);

            if (chosen) {
                items[idx] = { ...row, ...chosen };
            } else {
                const kept = { ...row, [col.key]: '' };
                getFilterKeys(col).forEach(k => {
                    if (row[k]) kept[k] = row[k];
                });
                items[idx] = kept;
            }

            if (onSelectChange) {
                onSelectChange(items[idx], idx, select.closest('tr'), col.key);
            }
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
                extensions:  col.extensions || ALLOWED_FILE_EXTENSIONS,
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

    // ---------- Контрол: checkbox ----------
    function createCheckboxControl(row, col, isEditMode) {
        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.disabled = !isEditMode;
        checkbox.checked = Boolean(row[col.key]);
        checkbox.addEventListener('change', (e) => {
            row[col.key] = e.target.checked;
        });
        return checkbox;
    }

    // ---------- Контрол: дата ----------
    // Хранение ISO (YYYY-MM-DD), в режиме просмотра показ ДД.ММ.ГГГГ.
    function createDateControl(row, col, isEditMode) {
        const raw = String(row[col.key] ?? '');

        if (!isEditMode) {
            const m = raw.match(/^(\d{4})-(\d{2})-(\d{2})/);
            return createSpan(m ? `${m[3]}.${m[2]}.${m[1]}` : (raw || '—'));
        }

        const input = document.createElement('input');
        input.type = 'date';
        input.value = raw.slice(0, 10);
        input.addEventListener('change', (e) => {
            row[col.key] = e.target.value;
        });
        return input;
    }

    // ---------- Контрол: целочисленный степпер ‹ 99 › (qty, версия) ----------
    // Ручной ввод запрещён: значение меняется только стрелками, поэтому
    // в поле физически не попадёт ни текст, ни десятичная дробь.
    // В режиме просмотра (disabled) стрелки прячутся в цвет фона (visibility),
    // ширина ячейки при этом не прыгает.
    function createIntStepper(getValue, setValue, { min = null, max = null, disabled = false } = {}) {
        const wrap = document.createElement('span');
        wrap.className = 'int-stepper';

        const minus = document.createElement('button');
        minus.type = 'button';
        minus.className = 'int-stepper__btn int-stepper__btn--minus';
        minus.textContent = '\u2039';   // ‹
        minus.disabled = disabled;

        const input = document.createElement('input');
        input.className = 'int-stepper__value';
        input.type = 'text';
        input.readOnly = true;
        input.value = getValue();

        const plus = document.createElement('button');
        plus.type = 'button';
        plus.className = 'int-stepper__btn int-stepper__btn--plus';
        plus.textContent = '\u203A';   // ›
        plus.disabled = disabled;

        const clamp = (n) => {
            if (min !== null && n < min) return min;
            if (max !== null && n > max) return max;
            return n;
        };
        const step = (delta) => {
            const cur = parseInt(input.value, 10);
            const base = Number.isNaN(cur) ? (min !== null ? min : 0) : cur;
            const next = clamp(base + delta);
            input.value = String(next);
            setValue(next);
        };

        minus.addEventListener('click', () => step(-1));
        plus.addEventListener('click', () => step(1));

        if (disabled) wrap.classList.add('int-stepper--disabled');

        wrap.append(minus, input, plus);
        return wrap;
    }

    global.tableCellControls = {
        createSpan,
        normalizeOption,
        getFilterKeys,
        matchesRowFilters,
        text:       createTextControl,
        simpleSelect:  createSimpleSelect,
        groupedSelect: createGroupedSelect,
        fileDialog: createFileDialogControl,
        checkbox:   createCheckboxControl,
        date:       createDateControl,
        intStepper: createIntStepper,
        fileExtensions: ALLOWED_FILE_EXTENSIONS,
    };
})(window);
