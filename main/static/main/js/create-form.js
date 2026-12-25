/**
 * Универсальный рендерер форм по декларативной схеме полей (window.createForm).
 * Поддерживает типы: text, integer (number), date, enum, fk.
 * Автоматически обрабатывает каскадную фильтрацию списков (depends_on / affects)
 * и группировку полей в одну строку (pairedFields, например сотрудник + дата).
 */
(function (global) {
    'use strict';
    const visibilityState  = new WeakMap();
    const visibilityBound  = new WeakSet();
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
            input.placeholder = `${field.placeholder || idx + 1}`;
            input.disabled = !isEditMode || Boolean(field.readonly);
            input.value = itemVal ?? '';

            input.addEventListener('input', (e) => {
                values[field.key][idx] = e.target.value;
            });

            arrayContainer.appendChild(input);
        });
    }

    function getCascadeKeys(field) {
        return Array.isArray(field.depends_on)
            ? field.depends_on
            : (field.depends_on ? [field.depends_on] : []);
    }

    function getFilteredOptions(field, allFields, values, sources) {
        const controllingKeys = getCascadeKeys(field);
        if (!controllingKeys.length) return field.options || [];

        const parentField = allFields.find(f => f.key === controllingKeys[0]);
        const filterKeys = Array.isArray(field.filter_by)
            ? field.filter_by
            : (parentField?.affects?.filter_by ? [parentField.affects.filter_by] : controllingKeys);

        const helperField = {
            options:      field.options || [],
            source_map:   field.source_map || parentField?.affects?.source_map || null,
            filterByKeys: filterKeys,
        };

        return global.cascadeHelper.filterOptions(
            controllingKeys,
            helperField,
            values,
            sources
        );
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
            const parentEmpty = field.depends_on && !String(values[field.depends_on] ?? '').trim();
            select.disabled = !isEditMode || parentEmpty;

            populateSelectOptions(
                select,
                getFilteredOptions(field, allFields, values, sources),
                val
            );

            select.addEventListener('change', (e) => {
                values[field.key] = e.target.value;

                // Рекурсивно сбрасываем и обновляем всю цепочку зависимых списков (category -> subcategory -> template_id)
                let currField = field;
                while (currField?.affects?.field && container) {
                    const childKey = currField.affects.field;
                    values[childKey] = '';

                    const childSelect = container.querySelector(`select[data-field-key="${childKey}"]`);
                    const childField  = allFields.find(f => f.key === childKey);

                    if (childSelect && childField) {
                        const isLocked = childField.depends_on && !String(values[childField.depends_on] ?? '').trim();
                        childSelect.disabled = !isEditMode || isLocked;
                        populateSelectOptions(
                            childSelect,
                            getFilteredOptions(childField, allFields, values, sources),
                            ''
                        );
                    }
                    currField = childField;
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
                        if (container) {
                            const depField = allFields.find(
                                f => f.controlled_by === field.key || (field.id && f.controlled_by === field.id)
                            );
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
                //label.appendChild(document.createTextNode(optLabel));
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
                    extensions:  field.extensions || global.tableCellControls.fileExtensions || null,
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
        // Нередактируемое отображение значения (контекстные строки в модалках)
        if (field.type === 'display') {
            const div = document.createElement('div');
            div.className = 'form-control-display';
            div.dataset.fieldKey = field.key;
            div.textContent = val === '' ? '—' : String(val);
            return div;
        }

        if (field.type === 'tick' || field.type === 'checkbox') {
            const checkbox = document.createElement('input');
            checkbox.type = 'checkbox';
            checkbox.className = 'checkbox-control';
            checkbox.dataset.fieldKey = field.key;
            checkbox.disabled = !isEditMode || Boolean(field.readonly);
            checkbox.checked = Boolean(values[field.key]);

            checkbox.addEventListener('change', () => {
                values[field.key] = checkbox.checked;
            });

            return checkbox;
        }

        // Целочисленное поле — степпер ‹ › без ручного ввода (единый контрол с qty)
        if (field.type === 'integer') {
            const stepper = global.tableCellControls.intStepper(
                () => values[field.key] ?? '',
                (n) => { values[field.key] = n; },
                {
                    min:      field.min !== undefined ? field.min : null,
                    max:      field.max !== undefined ? field.max : null,
                    disabled: !isEditMode || Boolean(field.readonly),
                }
            );
            stepper.dataset.fieldKey = field.key;
            stepper.classList.add('int-stepper--field'); // длинное белое поле, как у контролов рядом
            return stepper;
        }

        const input = document.createElement('input');
        input.className = 'form-control';
        input.dataset.fieldKey = field.key;
        input.disabled = !isEditMode || Boolean(field.readonly);
        input.placeholder = field.placeholder || '';
        input.type = field.type === 'date' ? 'date' : 'text';
        if (field.maxLength) input.maxLength = field.maxLength;
        if (field.min !== undefined) input.min = field.min;
        if (field.max !== undefined) input.max = field.max;
        input.value = val;

        input.addEventListener('input', (e) => {
            values[field.key] = e.target.value;
        });

        return input;
    }
    function updateDependentVisibility(container, fields, values) {
        if (!container) return;
        fields.forEach((f) => {
            if (!f.visible_when) return;
            const group = container.querySelector(`.field-group[data-field-key="${f.key}"]`);
            if (!group) return;

            const { field: parentKey, equals } = f.visible_when;
            const isVisible = String(values[parentKey] ?? '') === String(equals ?? '');
            group.classList.toggle('hidden', !isVisible);
        });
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
     *   - pairedInputClass: CSS-класс второго поля в паре (по умолчанию 'date-inline')
     */
    function render({
        container,
        fields = [],
        values = {},
        sources = {},
        isEditMode = true,
        pairedFields = {},
        dividerBeforeKeys = [],
        dividerClass = 'form-divider',
        pairedInputClass = 'date-inline',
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
            group.dataset.fieldKey = field.key;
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
    visibilityState.set(container, { fields, values });
    if (!visibilityBound.has(container)) {
        visibilityBound.add(container);
        const sync = () => {
            const state = visibilityState.get(container);
            if (state) updateDependentVisibility(container, state.fields, state.values);
        };
        container.addEventListener('change', sync);
        container.addEventListener('input',  sync);
    }
    updateDependentVisibility(container, fields, values);

    }

    global.createForm = {
        render,
        createControl,
    };
})(window);