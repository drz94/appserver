/**
 * Универсальный рендерер форм по декларативной схеме полей (window.createForm).
 * Поддерживает типы: text, integer (number), date, enum, fk.
 * Автоматически обрабатывает каскадную фильтрацию списков (depends_on / affects)
 * и группировку полей в одну строку (pairedFields, например сотрудник + дата).
 */
(function (global) {
    'use strict';

    function renderArrayItems(arrayContainer, field, values, isEditMode) {
        const group = arrayContainer.closest('.field-group');
        const arr = Array.isArray(values[field.key]) ? values[field.key] : [];

        if (arr.length === 0) {
            if (group) group.classList.add('hidden');
            arrayContainer.innerHTML = '';
            return;
        }

        if (group) group.classList.remove('hidden');
        arrayContainer.innerHTML = '';

        arr.forEach((itemVal, idx) => {
            const input = document.createElement('input');
            input.type = 'text';
            input.className = 'form-control axis-dependent-input';
            input.placeholder = `${field.itemPlaceholder || 'Ось'} ${idx + 1}`;
            input.disabled = !isEditMode || Boolean(field.readonly);
            input.value = itemVal ?? '';

            input.addEventListener('input', (e) => {
                values[field.key][idx] = e.target.value;
            });

            arrayContainer.appendChild(input);
        });
    }

    function getFilteredOptions(field, allFields, values, sources) {
        const baseOptions = field.options || [];
        if (!field.depends_on) return baseOptions;

        const parentField = allFields.find(f => f.key === field.depends_on);
        const parentValue = values[field.depends_on];

        // Пока родитель не выбран — список пуст (как в таблице связей)
        if (!parentValue) return [];

        // Вариант 1: фильтрация напрямую по свойству объекта (filter_by: "category" / "subcategory")
        const filterKey = parentField?.affects?.filter_by;
        if (filterKey) {
            return baseOptions.filter(o => String(o[filterKey] ?? '') === String(parentValue));
        }

        // Вариант 2: фильтрация через карту соответствий source_map (как в passport_manager)
        const sourceName = parentField?.affects?.source_map;
        if (!sourceName) return baseOptions;

        const map = (sources || {})[sourceName] || {};
        const allowed = map[parentValue];
        if (!allowed) return [];

        const allowedValues = Array.isArray(allowed)
            ? allowed.map(a => Array.isArray(a) ? a : (typeof a === 'object' ? a.value : a))
            : [];

        return baseOptions.filter(o => allowedValues.includes(o.value));
    }
    
    function populateSelectOptions(selectEl, options, selectedValue = '') {
        selectEl.innerHTML = '';

        const emptyOpt = document.createElement('option');
        emptyOpt.value = '';
        emptyOpt.textContent = '— Не выбрано —';
        selectEl.appendChild(emptyOpt);

        const groups = new Map();

        (options || []).forEach((opt) => {
            const val = String(opt.value ?? '');
            const optionEl = document.createElement('option');
            optionEl.value = val;
            optionEl.textContent = opt.label ?? val;
            if (val === String(selectedValue ?? '')) {
                optionEl.selected = true;
            }

            const groupName = opt.group || opt.category_display || '';
            if (!groupName) {
                selectEl.appendChild(optionEl);
                return;
            }

            if (!groups.has(groupName)) {
                const optgroup = document.createElement('optgroup');
                optgroup.label = groupName;
                groups.set(groupName, optgroup);
                selectEl.appendChild(optgroup);
            }
            groups.get(groupName).appendChild(optionEl);
        });
    }
    function createControl(field, { allFields, values, sources, isEditMode, container }) {
            const val = values[field.key] ?? '';

            if (field.type === 'enum' || field.type === 'fk') {
            const select = document.createElement('select');
            select.className = 'form-control';
            select.dataset.fieldKey = field.key;
            select.disabled = !isEditMode;

            populateSelectOptions(
                select,
                getFilteredOptions(field, allFields, values, sources),
                val
            );

            select.addEventListener('change', (e) => {
                values[field.key] = e.target.value;

                // Точечное обновление зависимого выпадающего списка без перерисовки формы
                if (field.affects?.field && container) {
                    const childKey = field.affects.field;
                    values[childKey] = '';

                    const childSelect = container.querySelector(`select[data-field-key="${childKey}"]`);
                    const childField = allFields.find(f => f.key === childKey);

                    if (childSelect && childField) {
                        populateSelectOptions(
                            childSelect,
                            getFilteredOptions(childField, allFields, values, sources),
                            ''
                        );
                    }
                }
            });

            return select;
        }
        if (field.type === 'radio') {
            const group = document.createElement('div');
            group.className = 'radio-group';
            if (field.id) group.id = field.id;
            group.dataset.fieldKey = field.key;

            const isNumeric = field.valueType === 'integer';

            (field.options || []).forEach(opt => {
                const optVal = typeof opt === 'object' ? opt.value : opt;
                const optLabel = typeof opt === 'object' ? opt.label : String(opt);

                const label = document.createElement('label');
                label.className = 'radio-label';

                const radio = document.createElement('input');
                radio.type = 'radio';
                radio.name = `radio_${field.key}`;
                radio.className = 'axis-input-radio';
                radio.value = optVal;
                radio.disabled = !isEditMode || Boolean(field.readonly);
                if (String(optVal) === String(val)) radio.checked = true;

                radio.addEventListener('change', () => {
                    const parsed = isNumeric ? parseInt(optVal, 10) : optVal;
                    values[field.key] = parsed;

                    // Если этим radio управляется dynamic_array — меняем его размер
                    if (field.id && container) {
                        const depField = allFields.find(f => f.controlled_by === field.id);
                        const depBox = depField && container.querySelector(
                            `.dynamic-array-container[data-field-key="${depField.key}"]`
                        );
                        if (depField && depBox) {
                            const count = parseInt(parsed, 10) || 0;
                            const oldArr = Array.isArray(values[depField.key]) ? values[depField.key] : [];
                            const nextArr = [];
                            for (let i = 0; i < count; i++) {
                                nextArr.push(oldArr[i] ?? '');
                            }
                            values[depField.key] = nextArr;
                            renderArrayItems(depBox, depField, values, isEditMode);
                        }
                    }
                });

                label.appendChild(radio);
                group.appendChild(label);
            });

            return group;
        }

        // 2. Динамический массив инпутов (зависит от radio через controlled_by)
        if (field.type === 'dynamic_array') {
            const box = document.createElement('div');
            box.className = 'dynamic-array-container';
            box.dataset.fieldKey = field.key;
            if (field.controlled_by) box.dataset.controlledBy = field.controlled_by;

            // Откладываем первичный рендер на микротаск, чтобы .field-group уже существовал
            Promise.resolve().then(() => {
                renderArrayItems(box, field, values, isEditMode);
            });

            return box;
        }
        if (field.type === 'filedialog') {
            const wrap = document.createElement('div');
            wrap.style.cssText = 'display:flex; gap:4px; align-items:center; width:100%;';

            const input = document.createElement('input');
            input.type = 'text';
            input.className = 'form-control';
            input.dataset.fieldKey = field.key;
            input.readOnly = true;
            input.disabled = !isEditMode || Boolean(field.readonly);
            input.placeholder = field.placeholder || 'Выберите файл...';
            input.value = val;
            input.style.cssText = 'cursor:pointer; flex:1; min-width:0;';

            const btn = document.createElement('button');
            btn.type = 'button';
            btn.title = 'Обзор';
            btn.disabled = !isEditMode || Boolean(field.readonly);
            btn.style.cssText = [
                'background: transparent',
                'border: 1px solid transparent',
                'border-radius: 4px',
                'padding: 4px 6px',
                'cursor: pointer',
                'display: inline-flex',
                'align-items: center',
                'justify-content: center',
                'flex-shrink: 0',
                'transition: border-color 0.15s ease',
            ].join(';');

            const icon = document.createElement('img');
            icon.src = field.iconUrl || '/static/main/img/folder.svg';
            icon.alt = 'Обзор';
            icon.style.cssText = 'width:18px; height:18px; display:block;';
            btn.appendChild(icon);

            btn.addEventListener('mouseenter', () => {
                if (!btn.disabled) btn.style.borderColor = 'var(--border-color, #888)';
            });
            btn.addEventListener('mouseleave', () => {
                btn.style.borderColor = 'transparent';
            });

            const openPicker = async () => {
                if (!isEditMode || field.readonly) return;
                if (!field.browseUrl || !global.createModal?.fileBrowser) {
                    console.warn('filedialog: не задан browseUrl в схеме поля', field.key);
                    return;
                }

                const chosen = await global.createModal.fileBrowser({
                    browseUrl:   field.browseUrl,
                    initialPath: values[field.key] || '',
                    title:       field.dialogTitle || `Выбор файла: ${field.title}`,
                    extensions:  field.extensions || null,
                });

                if (chosen) {
                    values[field.key] = chosen;
                    input.value = chosen;
                }
            };

            input.addEventListener('click', openPicker);
            btn.addEventListener('click', openPicker);

            wrap.append(input, btn);
            return wrap;
        }
        const input = document.createElement('input');
        input.className = 'form-control';
        input.dataset.fieldKey = field.key;
        input.disabled = !isEditMode || Boolean(field.readonly);
        input.placeholder = field.placeholder || '';
        input.type = field.type === 'integer'
            ? 'number'
            : (field.type === 'date' ? 'date' : 'text');
        if (field.maxLength) input.maxLength = field.maxLength;
        if (field.min !== undefined) input.min = field.min;
        input.value = val;

        if (input.type === 'date') {
            // Клик по полю открывает календарь (иконка скрыта в CSS)
            input.addEventListener('click', () => {
                try { input.showPicker(); } catch (e) { /* старый браузер — ручной ввод */ }
            });
        }
        input.addEventListener('input', (e) => {
            values[field.key] = e.target.value;
        });

        return input;
    }

    /**
     * Отрисовывает поля формы внутри container.
     *
     * @param {Object} opts
     *   - container: HTMLElement куда рендерить
     *   - fields: массив схем полей
     *   - values: объект со значениями (мутируется напрямую)
     *   - sources: справочники для фильтрации depends_on
     *   - isEditMode: boolean (разблокированы ли поля)
     *   - pairedFields: { created_by_id: 'created_at', ... } — поля для вывода в одну строку
     *   - dividerBeforeKeys: Set или массив ключей, перед первым из которых ставится разделитель
     *   - dividerClass: CSS-класс разделителя (по умолчанию 'pm-audit-divider')
     *   - pairedInputClass: CSS-класс второго поля в паре (по умолчанию 'pm-date-inline')
     */
    function render({
        container,
        fields = [],
        values = {},
        sources = {},
        isEditMode = true,
        pairedFields = {},
        dividerBeforeKeys = [],
        dividerClass = 'pm-audit-divider',
        pairedInputClass = 'pm-date-inline',
    }) {
        if (!container) return;
        container.innerHTML = '';

        const skippedKeys = new Set(Object.values(pairedFields));
        const dividerKeys = new Set(dividerBeforeKeys);
        let dividerAdded = false;

        fields.forEach(field => {
            if (skippedKeys.has(field.key)) return;

            if (dividerKeys.has(field.key) && !dividerAdded) {
                const divider = document.createElement('div');
                divider.className = dividerClass;
                container.appendChild(divider);
                dividerAdded = true;
            }

            const group = document.createElement('div');
            group.className = 'field-group';

            const label = document.createElement('label');
            label.textContent = field.required
                ? `${field.title} *:`
                : `${field.title}:`;
            group.appendChild(label);

            group.appendChild(createControl(field, {
                allFields: fields,
                values,
                sources,
                isEditMode,
                container,
            }));

            const pairedKey = pairedFields[field.key];
            if (pairedKey) {
                const pairedField = fields.find(f => f.key === pairedKey);
                if (pairedField) {
                    const pairedControl = createControl(pairedField, {
                        allFields: fields,
                        values,
                        sources,
                        isEditMode,
                        container,
                    });
                    pairedControl.classList.add(pairedInputClass);
                    pairedControl.title = pairedField.title;
                    group.appendChild(pairedControl);
                }
            }

            container.appendChild(group);
        });
    }

    global.createForm = {
        render,
        createControl,
    };
})(window);