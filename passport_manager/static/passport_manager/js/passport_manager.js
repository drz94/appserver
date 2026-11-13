document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('pm-urls').textContent);

    // =======================================================================
    // 1. DOM nodes
    // =======================================================================
    const nodes = {
        treePanel:      document.querySelector('.sidebar-panel'),
        welcome:        document.getElementById('welcomeMessage'),
        form:           document.getElementById('deviceForm'),
        title:          document.getElementById('device-config-form-title'),
        passportTitle:  document.getElementById('pm-passport-title'),
        relationsTitle: document.getElementById('pm-relations-title'),
        metaFields:     document.getElementById('pm-meta-fields'),
        passportWrap:   document.getElementById('pm-passport-table-wrap'),
        relationsWrap:  document.getElementById('pm-relations-table-wrap'),
        csrf:           document.querySelector('[name=csrfmiddlewaretoken]'),
        actions:        document.getElementById('dynamic-actions-container'),
        editBtn:        document.getElementById('editBtn'),
        saveBtn:        document.getElementById('saveBtn'),
        deleteBtn:      document.getElementById('deleteBtn'),

        // Кнопки и элементы модалки
        addDeviceBtn:   document.getElementById('addDevicePassportBtn'),
        addCompBtn:     document.getElementById('addCompPassportBtn'),
        createModal:    document.getElementById('createModal'),
        createForm:     document.getElementById('createForm'),
        createTitle:    document.getElementById('createModalTitle'),
        createFields:   document.getElementById('createModalFields'),
        createCancel:   document.getElementById('createCancelBtn'),
    };

    // =======================================================================
    // 2. State
    // =======================================================================
    let currentObjectType = null;
    let currentObjectId   = null;
    let isEditMode        = false;
    let payload           = null;
    let values            = {};
    let rows              = [];
    let relations         = [];

    // Состояние модалки
    let createObjType = null;
    let createValues = {};
    let createSchema = [];
    let createSources = {}; // Храним источники для модалки
    // Проверяем, создавали ли мы только что объект
    let newlyCreated = null;
    const stored = sessionStorage.getItem('lastCreatedObj');
    if (stored) {
        newlyCreated = JSON.parse(stored);
        sessionStorage.removeItem('lastCreatedObj'); // Очищаем, чтобы не срабатывало при F5
    }
    // =======================================================================
    // 3. API Helper
    // =======================================================================
    async function apiRequest(url, options = {}) {
        document.body.style.cursor = 'wait';
        if (nodes.form) nodes.form.classList.add('loading-state');
        try {
            const response = await fetch(url, {
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken':  nodes.csrf.value,
                },
                ...options,
            });
            const data = await response.json();
            if (!response.ok || !data.success) {
                throw new Error(data.error || 'Ошибка сервера');
            }
            return data;
        } catch (err) {
            alert(err.message);
            return null;
        } finally {
            document.body.style.cursor = 'default';
            if (nodes.form) nodes.form.classList.remove('loading-state');
        }
    }

    // =======================================================================
    // 4. Управление режимом редактирования
    // =======================================================================
    function toggleInputs(disabled) {
        isEditMode = !disabled;
        nodes.form.classList.toggle('edit-mode', isEditMode);

        nodes.editBtn.disabled = !disabled;
        nodes.saveBtn.disabled = disabled;

        if (payload) {
            renderMetaFields();
            renderPassportTable();
            renderRelationsTable();
        }
    }

    function resetInterface() {
        currentObjectId   = null;
        currentObjectType = null;
        payload           = null;
        isEditMode        = false;

        nodes.form.style.display           = 'none';
        nodes.actions.style.visibility     = 'hidden';
        nodes.welcome.style.display        = 'block';
        nodes.title.firstChild.textContent = 'Начало работы';
        nodes.treePanel.querySelectorAll('.list-item')
            .forEach(d => d.classList.remove('active'));
    }

    // =======================================================================
    // 5. Выбор изделия в дереве
    // =======================================================================
    document.querySelectorAll('.pm-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.pm-tab, .pm-tree-panel')
                .forEach(el => el.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById(`tab-${tab.dataset.tab}`).classList.add('active');
        });
    });

    nodes.treePanel.addEventListener('click', (e) => {
        const item = e.target.closest('.pm-tree-node');
        if (!item || item.classList.contains('active')) return;

        if (isEditMode && !confirm('Изменения не сохранены. Продолжить?')) {
            return;
        }

        nodes.treePanel.querySelectorAll('.list-item')
            .forEach(d => d.classList.remove('active'));
        item.classList.add('active');
        selectItem(item.dataset.type, item.dataset.id);
    });

    async function selectItem(type, id) {
        const param = type === 'device'
            ? `device_template_id=${id}`
            : `component_template_id=${id}`;

        const data = await apiRequest(`${urls.get_template}?${param}`);
        if (!data) return;

        currentObjectType = type;
        currentObjectId   = Number(id);
        payload           = data;
        values            = { ...(data.values || {}) };
        rows              = (data.rows || []).map(r => ({ ...r }));
        relations         = (data.relations || []).map(r => ({ ...r }));

        nodes.welcome.style.display        = 'none';
        nodes.form.style.display           = 'block';
        nodes.actions.style.visibility     = 'visible';
        nodes.title.firstChild.textContent = data.panel_title;
        nodes.passportTitle.textContent    = data.passport_section_title;
        nodes.relationsTitle.textContent   = data.relations_section_title;

        toggleInputs(true);
    }
    if (newlyCreated) {
            setTimeout(() => {
                // 1. Находим элемент в дереве
                const treeNode = document.querySelector(`.pm-tree-node[data-type="${newlyCreated.type}"][data-id="${newlyCreated.id}"]`);

                if (treeNode) {
                    // 2. Раскрываем <details>
                    let parent = treeNode.closest('details');
                    while (parent) {
                        parent.open = true;
                        parent = parent.parentElement.closest('details');
                    }

                    // 3. Подсвечиваем
                    nodes.treePanel.querySelectorAll('.list-item').forEach(d => d.classList.remove('active'));
                    treeNode.classList.add('active');

                    // 4. Переключаем вкладку
                    if (newlyCreated.type === 'component') {
                        document.querySelector('.pm-tab[data-tab="components"]')?.click();
                    } else if (newlyCreated.type === 'device') {
                        document.querySelector('.pm-tab[data-tab="devices"]')?.click();
                    }
                }

                // 5. Открываем форму справа
                selectItem(newlyCreated.type, newlyCreated.id);
            }, 100);
        }
    // =======================================================================
    // 6. Кнопки Edit / Save / Delete
    // =======================================================================
    nodes.editBtn.addEventListener('click', () => toggleInputs(false));

    nodes.saveBtn.addEventListener('click', async () => {
        if (!isEditMode || !currentObjectId) return;

        for (const field of payload.fields) {
            if (field.required && !String(values[field.key] ?? '').trim()) {
                alert(`Заполните обязательное поле: «${field.title}»`);
                nodes.metaFields
                    .querySelector(`[data-field-key="${field.key}"]`)
                    ?.focus();
                return;
            }
        }

        const relationIds = relations
            .map(r => Number(r.id))
            .filter(id => Number.isInteger(id) && id > 0);

        const result = await apiRequest(urls.save_template, {
            method: 'POST',
            body: JSON.stringify({
                object_type:  currentObjectType,
                object_id:    currentObjectId,
                values:       values,
                rows:         rows,
                relation_ids: relationIds,
            }),
        });

        if (result) {
            alert('Сохранено успешно!');
            await selectItem(currentObjectType, currentObjectId);
        }
    });

    nodes.deleteBtn.addEventListener('click', async () => {
        if (!currentObjectId
            || !confirm(`Удалить ${nodes.title.firstChild.textContent.trim()}?`)) {
            return;
        }

        const allNodes = Array.from(nodes.treePanel.querySelectorAll('.pm-tree-node'));
        const currentIndex = allNodes.findIndex(n =>
            n.dataset.type === currentObjectType && String(n.dataset.id) === String(currentObjectId)
        );

        let nextNode = null;
        if (allNodes.length > 1) {
            nextNode = allNodes[currentIndex + 1] || allNodes[currentIndex - 1];
        }

        // Если есть следующий — сохраняем его. Если нет (удаляем последний) — очищаем.
        if (nextNode) {
            sessionStorage.setItem('lastCreatedObj', JSON.stringify({
                type: nextNode.dataset.type,
                id: nextNode.dataset.id
            }));
        } else {
            sessionStorage.removeItem('lastCreatedObj'); // ← ВАЖНО
        }

        const result = await apiRequest(urls.delete_template, {
            method: 'POST',
            body: JSON.stringify({
                object_type: currentObjectType,
                object_id:   currentObjectId,
            }),
        });

        if (result) {
            isEditMode = false;
            resetInterface();
            location.reload();
        }
    });

    // =======================================================================
    // 7. Рендер базовых полей
    // =======================================================================
    function renderMetaFields() {
        nodes.metaFields.innerHTML = '';
        const fields = payload.fields || [];

        const auditPairs = {
            created_by_id: 'created_at',
            updated_by_id: 'updated_at',
        };
        const skippedKeys = new Set(Object.values(auditPairs));
        let auditDividerAdded = false;

        fields.forEach(field => {
            if (skippedKeys.has(field.key)) return;

            const group = document.createElement('div');
            group.className = 'field-group';
            if (auditPairs[field.key] && !auditDividerAdded) {
                const divider = document.createElement('div');
                divider.className = 'pm-audit-divider';
                nodes.metaFields.appendChild(divider);
                auditDividerAdded = true;
            }

            const label = document.createElement('label');
            label.textContent = field.required ? `${field.title} *:` : `${field.title}:`;
            group.appendChild(label);

            group.appendChild(createControl(field, fields));

            const pairedDateKey = auditPairs[field.key];
            if (pairedDateKey) {
                const dateField = fields.find(f => f.key === pairedDateKey);
                if (dateField) {
                    const dateInput = createControl(dateField, fields);
                    dateInput.classList.add('pm-date-inline');
                    dateInput.title = dateField.title;
                    group.appendChild(dateInput);
                }
            }

            nodes.metaFields.appendChild(group);
        });
    }

    function createControl(field, allFields) {
        const val = values[field.key] ?? '';

        if (field.type === 'enum' || field.type === 'fk') {
            const select = document.createElement('select');
            select.className = 'form-control';
            select.dataset.fieldKey = field.key;
            select.disabled = !isEditMode;

            select.innerHTML = '<option value="">— Не выбрано —</option>';
            const options = getFilteredOptions(field, allFields);
            options.forEach(opt => {
                const option = document.createElement('option');
                option.value = opt.value;
                option.textContent = opt.label;
                if (String(opt.value) === String(val)) option.selected = true;
                select.appendChild(option);
            });

            select.addEventListener('change', (e) => {
                values[field.key] = e.target.value;
                if (field.affects?.field) {
                    values[field.affects.field] = '';
                    renderMetaFields();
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

    function getFilteredOptions(field, allFields) {
        const baseOptions = field.options || [];
        if (!field.depends_on) return baseOptions;

        const parentField = allFields.find(f => f.key === field.depends_on);
        const parentValue = values[field.depends_on];

        if (!parentValue) return [];

        const sourceName = parentField?.affects?.source_map;
        if (!sourceName) return baseOptions;

        const map = payload.sources?.[sourceName] || {};
        const allowed = map[parentValue];

        if (!allowed) return [];

        const allowedValues = Array.isArray(allowed)
            ? allowed.map(a => Array.isArray(a) ? a[0] : (typeof a === 'object' ? a.value : a))
            : [];

        return baseOptions.filter(o => allowedValues.includes(o.value));
    }

    // =======================================================================
    // 8. Рендер таблиц (Паспорт и Состав прибора / Входимость)
    // =======================================================================
    function renderPassportTable() {
        renderUnifiedTable({
            container: nodes.passportWrap,
            columns:   payload.table_schemas.passport,
            items:     rows,
            emptyText: 'Операций в паспорте пока нет.',
            onAddRow: (idx) => {
                rows.splice(idx + 1, 0, { operation: '', content: '', norm: 'Соотв' });
                renderPassportTable();
            },
            onDeleteRow: (idx) => {
                rows.splice(idx, 1);
                renderPassportTable();
            },
            renderCell: (row, col, idx) => {
                if (col.key === 'order') {
                    return document.createTextNode(String(idx + 1));
                }
                return createTextControl(row, col);
            },
        });
    }

    function renderRelationsTable() {
        const schemaKey = payload.relations_schema_key;
        const available = payload.available_relations || [];

        renderUnifiedTable({
            container: nodes.relationsWrap,
            columns:   payload.table_schemas[schemaKey],
            items:     relations,
            emptyText: currentObjectType === 'device'
                ? 'В состав прибора пока не добавлены компоненты.'
                : 'Компонент пока не входит ни в один прибор.',
            onAddRow: (idx) => {
                relations.splice(idx + 1, 0, { id: '' });
                renderRelationsTable();
            },
            onDeleteRow: (idx) => {
                relations.splice(idx, 1);
                renderRelationsTable();
            },
            renderCell: (row, col, idx) => {
                if (col.key === 'order') {
                    return document.createTextNode(String(idx + 1));
                }

                if (col.type === 'select') {
                    const select = document.createElement('select');
                    select.disabled = !isEditMode;
                    select.className = 'pm-select';

                    select.innerHTML = '<option value="">— Выберите —</option>';

                    const selectedIds = relations.map(r => String(r.id)).filter(Boolean);

                    const grouped = {};
                    available.forEach(item => {
                        if (selectedIds.includes(String(item.id)) && String(item.id) !== String(row.id)) {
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

                        Object.entries(subcats).forEach(([subName, items]) => {
                            items.forEach(item => {
                                const opt = document.createElement('option');
                                opt.value = item.id;
                                opt.textContent = item.short_name
                                    ? `${item.short_name} [${item.designation}]`
                                    : item.designation;

                                if (String(item.id) === String(row.id)) opt.selected = true;
                                catGroup.appendChild(opt);
                            });
                        });
                        select.appendChild(catGroup);
                    });

                    select.addEventListener('change', (e) => {
                        const chosen = available.find(x => String(x.id) === e.target.value);
                        relations[idx] = chosen ? { ...chosen } : { id: '' };
                        renderRelationsTable();
                    });
                    return select;
                }

                return document.createTextNode(row[col.key] || '—');
            },
        });
    }

    function createTextControl(row, col) {
        const isMultiline = ['operation', 'content'].includes(col.key);
        const input = isMultiline ? document.createElement('textarea') : document.createElement('input');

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
            });
            setTimeout(autoResize, 0);
        } else {
            input.addEventListener('input', (e) => {
                row[col.key] = e.target.value;
            });
        }
        return input;
    }

    function renderUnifiedTable({
        container, columns, items, emptyText,
        onAddRow, onDeleteRow, renderCell,
    }) {
        container.innerHTML = '';

        if (!items.length) {
            const emptyBox = document.createElement('div');
            emptyBox.className = 'data-table-empty';
            emptyBox.innerHTML = `<span>${emptyText}</span>`;

            if (isEditMode) {
                const addBtn = document.createElement('button');
                addBtn.type = 'button';
                addBtn.className = 'row-actions-btn--add';
                addBtn.textContent = '+';
                addBtn.addEventListener('click', () => onAddRow(-1));
                emptyBox.appendChild(addBtn);
            }

            container.appendChild(emptyBox);
            return;
        }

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
        //headTr.insertAdjacentHTML('beforeend', '<th class="pm-col-actions"></th>');
        thead.appendChild(headTr);
        table.appendChild(thead);

        const tbody = document.createElement('tbody');
        items.forEach((item, idx) => {
            const tr = document.createElement('tr');
            tr.tabIndex = 0;

            columns.forEach(col => {
                const td = document.createElement('td');
                td.appendChild(renderCell(item, col, idx));
                tr.appendChild(td);
            });

            // Добавляем кнопки ВНУТРЬ последней ячейки
            if (isEditMode) {
                const lastTd = tr.lastElementChild;
                if (lastTd) {
                    const wrap = document.createElement('div');
                    wrap.className = 'table-row-actions-btn';
                    wrap.innerHTML = `
                        <button type="button" class="row-actions-btn--add" title="Добавить">+</button>
                        <button type="button" class="row-actions-btn--del" title="Удалить">×</button>
                    `;

                    wrap.querySelector('.row-actions-btn--add').addEventListener('click', () => onAddRow(idx));
                    wrap.querySelector('.row-actions-btn--del').addEventListener('click', () => onDeleteRow(idx));

                    lastTd.appendChild(wrap);
                }
            }

            tbody.appendChild(tr);
        });
        table.appendChild(tbody);

        container.appendChild(table);
    }

    // =======================================================================
    // 9. Модалка создания
    // =======================================================================
    nodes.addDeviceBtn.addEventListener('click', () => openCreateModal('device'));
    nodes.addCompBtn.addEventListener('click', () => openCreateModal('component'));
    nodes.createCancel.addEventListener('click', () => nodes.createModal.close());

    async function openCreateModal(type) {
        createObjType = type;
        createValues = {};

        // Запрашиваем схему с бэкенда
        const data = await apiRequest(`${urls.get_schema}?type=${type}`);
        if (!data) return;

        createSchema = data.fields;
        createSources = data.sources || {};

        nodes.createTitle.textContent = type === 'device' ? 'Создание прибора' : 'Создание компонента';
        renderCreateFields();
        nodes.createModal.showModal();
    }

    function renderCreateFields() {
        nodes.createFields.innerHTML = '';
        createSchema.forEach(field => {
            // Пропускаем поля паспорта (они создадутся на бэке)
            if (field.target === 'PassportTemplate') return;

            const group = document.createElement('div');
            group.className = 'field-group';

            const label = document.createElement('label');
            label.textContent = field.required ? `${field.title} *:` : `${field.title}:`;
            group.appendChild(label);

            group.appendChild(createControlForModal(field));
            nodes.createFields.appendChild(group);
        });
    }

    function createControlForModal(field) {
        const val = createValues[field.key] ?? '';
        const isSelect = field.type === 'enum' || field.type === 'fk';

        let el;
        if (isSelect) {
            el = document.createElement('select');
            el.className = 'form-control';
            el.innerHTML = '<option value="">— Не выбрано —</option>';

            let opts = field.options || [];
            if (field.depends_on) {
                const parentVal = createValues[field.depends_on];
                if (parentVal) {
                    const parentField = createSchema.find(f => f.key === field.depends_on);
                    const sourceName = parentField?.affects?.source_map;
                    // Используем createSources вместо payload.sources!
                    const map = createSources[sourceName] || {};
                    const allowed = map[parentVal] || [];
                    const allowedValues = allowed.map(a => Array.isArray(a) ? a[0] : (a.value || a));
                    opts = opts.filter(o => allowedValues.includes(o.value));
                } else {
                    opts = [];
                }
            }

            opts.forEach(o => {
                const opt = document.createElement('option');
                opt.value = o.value;
                opt.textContent = o.label;
                if (String(o.value) === String(val)) opt.selected = true;
                el.appendChild(opt);
            });

            el.addEventListener('change', (e) => {
                createValues[field.key] = e.target.value;
                if (field.affects?.field) {
                    createValues[field.affects.field] = '';
                    renderCreateFields(); // Перерисовываем для каскада
                }
            });
        } else {
            el = document.createElement('input');
            el.type = field.type === 'integer' ? 'number' : 'text';
            el.className = 'form-control';
            el.value = val;
            el.placeholder = field.placeholder || '';
            el.addEventListener('input', (e) => {
                createValues[field.key] = e.target.value;
            });
        }
        return el;
    }

    nodes.createForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        for (const f of createSchema) {
            if (f.target === 'PassportTemplate') continue;
            if (f.required && !String(createValues[f.key] ?? '').trim()) {
                alert(`Заполните обязательное поле: ${f.title}`);
                return;
            }
        }

        const result = await apiRequest(urls.create_object, {
            method: 'POST',
            body: JSON.stringify({
                object_type: createObjType,
                values: createValues
            }),
        });

        if (result) {
            nodes.createModal.close();
            // Сохраняем ID в sessionStorage перед перезагрузкой
            sessionStorage.setItem('lastCreatedObj', JSON.stringify({
                type: createObjType,
                id: result.object_id
            }));
            location.reload();
        }
    });

    // =======================================================================
    // 10. Предупреждение при закрытии
    // =======================================================================
    window.addEventListener('beforeunload', (e) => {
        if (isEditMode) {
            e.preventDefault();
            e.returnValue = '';
        }
    });
});