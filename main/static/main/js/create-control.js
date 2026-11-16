/**
 * Универсальный рендерер форм по декларативной схеме полей (window.createForm).
 * Поддерживает типы: text, integer (number), date, enum, fk.
 * Автоматически обрабатывает каскадную фильтрацию списков (depends_on / affects)
 * и группировку полей в одну строку (pairedFields, например сотрудник + дата).
 */
(function (global) {
    'use strict';

    function getFilteredOptions(field, allFields, values, sources) {
        const baseOptions = field.options || [];
        if (!field.depends_on) return baseOptions;

        const parentField = allFields.find(f => f.key === field.depends_on);
        const parentValue = values[field.depends_on];
        if (!parentValue) return [];

        const sourceName = parentField?.affects?.source_map;
        if (!sourceName) return baseOptions;

        const map = (sources || {})[sourceName] || {};
        const allowed = map[parentValue];
        if (!allowed) return [];

        const allowedValues = Array.isArray(allowed)
            ? allowed.map(a => Array.isArray(a) ? a[0] : (typeof a === 'object' ? a.value : a))
            : [];

        return baseOptions.filter(o => allowedValues.includes(o.value));
    }

    function createControl(field, { allFields, values, sources, isEditMode, container }) {
        const val = values[field.key] ?? '';

        if (field.type === 'enum' || field.type === 'fk') {
            const select = document.createElement('select');
            select.className = 'form-control';
            select.dataset.fieldKey = field.key;
            select.disabled = !isEditMode;
            select.innerHTML = '<option value="">— Не выбрано —</option>';

            getFilteredOptions(field, allFields, values, sources).forEach(opt => {
                const option = document.createElement('option');
                option.value = opt.value;
                option.textContent = opt.label;
                if (String(opt.value) === String(val)) option.selected = true;
                select.appendChild(option);
            });

            select.addEventListener('change', (e) => {
                values[field.key] = e.target.value;

                // Точечное обновление зависимого выпадающего списка без перерисовки формы
                if (field.affects?.field && container) {
                    const childKey = field.affects.field;
                    values[childKey] = '';

                    const childSelect = container.querySelector(`select[data-field-key="${childKey}"]`);
                    const childField = allFields.find(f => f.key === childKey);

                    if (childSelect && childField) {
                        childSelect.innerHTML = '<option value="">— Не выбрано —</option>';
                        getFilteredOptions(childField, allFields, values, sources).forEach(opt => {
                            const option = document.createElement('option');
                            option.value = opt.value;
                            option.textContent = opt.label;
                            childSelect.appendChild(option);
                        });
                    }
                }
            });

            return select;
        }

        const input = document.createElement('input');
        input.className = 'form-control';
        input.dataset.fieldKey = field.key;
        input.disabled = !isEditMode;
        input.placeholder = field.placeholder || '';
        input.type = field.type === 'integer'
            ? 'number'
            : (field.type === 'date' ? 'date' : 'text');

        if (field.min !== undefined) input.min = field.min;
        input.value = val;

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