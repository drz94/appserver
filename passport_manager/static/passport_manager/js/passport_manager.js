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

        addDeviceBtn:   document.getElementById('addDevicePassportBtn'),
        addCompBtn:     document.getElementById('addCompPassportBtn'),
        createModal:    document.getElementById('createModal'),
        createForm:     document.getElementById('createForm'),
        createTitle:    document.getElementById('createModalTitle'),
        createFields:   document.getElementById('createModalFields'),
        createCancel:   document.getElementById('createCancelBtn'),
    };

    // =======================================================================
    // 2. Состояние
    // =======================================================================
    // pageData — общий кеш (аналог devicesData в configuration_manager).
    //   {
    //     table_schemas:         {...},   // заполняется при первом ответе
    //     sources:               {...},
    //     schemas:               {device: [], component: []},
    //     relations_schema_key:  {device, component},
    //     available_relations:   {device: [], component: []},
    //     devices:    {id: {panel_title, values, rows, relations}},
    //     components: {id: {panel_title, values, rows, relations}},
    //   }
    let pageData = {
        table_schemas:         {},
        sources:               {},
        schemas:               { device: [], component: [] },
        relations_schema_key:  { device: 'device_relations', component: 'component_relations' },
        available_relations:   { device: [], component: [] },
        devices:               {},
        components:            {},
    };

    let currentType    = null;   // 'device' | 'component'
    let currentId      = null;   // number
    let payload        = null;   // локальная копия для рендера и правок
    let isEditMode     = false;
    let baseTitle      = 'Начало работы';
    let baseEntityName = '';

    // Токен актуальности запроса (защита от гонок при быстрых кликах)
    let loadSeq = 0;

    // Состояние модалки
    let createObjType = null;
    let createValues  = {};
    let createSchema  = [];
    let createSources = {};

    // =======================================================================
    // 3. API Helper (НЕ трогает форму — только курсор)
    // =======================================================================
    async function apiRequest(url, options = {}) {
        document.body.style.cursor = 'wait';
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
        }
    }

    function bucket(type) {
        return type === 'device' ? pageData.devices : pageData.components;
    }

    function getEntry(type, id) {
        return bucket(type)?.[id] || null;
    }

    // Заполняет общие метаданные схемы из ответа get_template
    function absorbMeta(data) {
        if (data.table_schemas)         pageData.table_schemas = data.table_schemas;
        if (data.sources)               pageData.sources = data.sources;
        if (data.available_relations)   pageData.available_relations = data.available_relations;
        if (data.relations_schema_key)  pageData.relations_schema_key = data.relations_schema_key;
        if (data.fields) {
            const type = data.object_type;
            if (type === 'device' || type === 'component') {
                pageData.schemas[type] = data.fields;
            }
        }
    }

    // =======================================================================
    // 4. Рендер дерева (после save/delete/create, как раньше)
    // =======================================================================
    function renderTrees(trees) {
        if (!trees) return;

        const buildTreeHtml = (treeData, objType) => {
            const entries = Object.entries(treeData || {});
            if (!entries.length) return '<div class="empty-tree-msg">Тут пусто</div>';
            return entries.map(([catName, subcats]) => `
                <details class="pm-tree-cat" open>
                    <summary>${catName}</summary>
                    ${Object.entries(subcats).map(([subcatName, items]) => `
                        <details class="pm-tree-subcat" open>
                            <summary>${subcatName}</summary>
                            ${items.map(item => `
                                <div class="list-item pm-tree-node" data-type="${objType}" data-id="${item.id}">
                                    <span class="list-item-title">${item.title}</span>
                                </div>
                            `).join('')}
                        </details>
                    `).join('')}
                </details>
            `).join('');
        };

        const devContainer  = document.getElementById('tab-devices');
        const compContainer = document.getElementById('tab-components');
        if (devContainer && trees.devices_tree)   devContainer.innerHTML  = buildTreeHtml(trees.devices_tree, 'device');
        if (compContainer && trees.component_tree) compContainer.innerHTML = buildTreeHtml(trees.component_tree, 'component');
    }

    function highlightTreeNode(type, id) {
        const targetTab = type === 'component' ? 'components' : 'devices';
        const tabBtn = document.querySelector(`.pm-tab[data-tab="${targetTab}"]`);
        if (tabBtn && !tabBtn.classList.contains('active')) tabBtn.click();

        nodes.treePanel.querySelectorAll('.pm-tree-node, .list-item')
            .forEach(d => d.classList.remove('active'));

        const treeNode = document.querySelector(
            `.pm-tree-node[data-type="${type}"][data-id="${String(id)}"]`
        );
        if (treeNode) {
            let parent = treeNode.closest('details');
            while (parent) {
                parent.open = true;
                parent = parent.parentElement?.closest('details');
            }
            treeNode.classList.add('active');
            treeNode.scrollIntoView({ block: 'center', behavior: 'smooth' });
        }
    }

    // =======================================================================
    // 5. Режим редактирования / действия
    // =======================================================================
    function toggleInputs(disabled) {
        isEditMode = !disabled;
        nodes.form.classList.toggle('edit-mode', isEditMode);

        if (currentId && baseEntityName) {
            nodes.title.firstChild.textContent = isEditMode
                ? 'Редактирование паспорта: ' + baseEntityName
                : baseTitle;
        }

        if (payload) {
            renderMetaFields();
            renderPassportTable();
            renderRelationsTable();
        }
        updateActionsState();
    }

    function updateActionsState() {
        const hasSelection = !!currentId;
        nodes.editBtn.disabled   = !hasSelection || isEditMode;
        nodes.saveBtn.disabled   = !hasSelection || !isEditMode;
        nodes.deleteBtn.disabled = !hasSelection || isEditMode;
    }

    function resetInterface() {
        currentType    = null;
        currentId      = null;
        payload        = null;
        isEditMode     = false;
        baseEntityName = '';
        baseTitle      = 'Начало работы';

        nodes.title.firstChild.textContent = baseTitle;
        nodes.form.style.display           = 'none';
        nodes.actions.style.visibility     = 'hidden';
        nodes.welcome.style.display        = 'block';
        nodes.treePanel.querySelectorAll('.pm-tree-node, .list-item')
            .forEach(d => d.classList.remove('active'));

        updateActionsState();
    }

    // =======================================================================
    // 6. Табы
    // =======================================================================
    document.querySelectorAll('.pm-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.pm-tab, .pm-tree-panel')
                .forEach(el => el.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById(`tab-${tab.dataset.tab}`).classList.add('active');
        });
    });

    // =======================================================================
    // 7. Клик по дереву
    // =======================================================================
    nodes.treePanel.addEventListener('click', async (e) => {
        const item = e.target.closest('.pm-tree-node');
        if (!item || item.classList.contains('active')) return;

        if (isEditMode && !confirm('Изменения не сохранены. Продолжить?')) return;

        const type = item.dataset.type;
        const id   = Number(item.dataset.id);

        // Гарантируем загрузку данных объекта (сеть — только при первом клике)
        const ok = await ensureLoaded(type, id);
        if (!ok) return;

        // Теперь — синхронный рендер из кеша
        nodes.treePanel.querySelectorAll('.pm-tree-node, .list-item')
            .forEach(d => d.classList.remove('active'));
        item.classList.add('active');

        selectItem(type, id);
    });

    // Загрузка объекта в pageData (если ещё нет)
    async function ensureLoaded(type, id) {
        if (getEntry(type, id)) return true;

        const seq = ++loadSeq;
        const param = type === 'device'
            ? `device_template_id=${id}`
            : `component_template_id=${id}`;

        const data = await apiRequest(`${urls.get_template}?${param}`);
        if (!data) return false;

        // Пока ждали, пользователь уже кликнул по другому узлу — игнорируем
        if (seq !== loadSeq) return false;

        absorbMeta(data);

        bucket(type)[id] = {
            panel_title: data.panel_title,
            values:      data.values      || {},
            rows:        data.rows        || [],
            relations:   data.relations   || [],
        };
        return true;
    }

    // =======================================================================
    // 8. СИНХРОННЫЙ selectItem — рендер из pageData
    // =======================================================================
    function selectItem(type, id) {
        const entry = getEntry(type, id);
        if (!entry) {
            alert('Данные не загружены. Обновите страницу.');
            return;
        }

        currentType = type;
        currentId   = id;

        // «Снимок» под текущий рендер, чтобы правки не портили кеш до сохранения
        payload = {
            table_schemas:        pageData.table_schemas,
            sources:              pageData.sources,
            fields:               pageData.schemas[type],
            relations_schema_key: pageData.relations_schema_key[type],
            available_relations:  pageData.available_relations[type] || [],
            panel_title:          entry.panel_title,
            values:               { ...(entry.values || {}) },
            rows:                 (entry.rows || []).map(r => ({ ...r })),
            relations:            (entry.relations || []).map(r => ({ ...r })),
        };

        baseEntityName = entry.panel_title || 'Без названия';
        const typeStr  = type === 'device' ? 'прибора' : 'компонента';
        baseTitle      = `Паспорт ${typeStr}: ${baseEntityName}`;

        // Заголовки секций
        const sectionTitles = {
            passport:            'Паспорт',
            device_relations:    'Состав прибора',
            component_relations: 'Входимость',
        };
        nodes.passportTitle.textContent  =
            sectionTitles.passport;
        nodes.relationsTitle.textContent =
            sectionTitles[payload.relations_schema_key] || 'Связи';

        nodes.welcome.style.display    = 'none';
        nodes.form.style.display       = 'block';
        nodes.actions.style.visibility = 'visible';
        nodes.title.firstChild.textContent = baseTitle;

        toggleInputs(true);
    }

    // =======================================================================
    // 9. Edit / Save / Delete
    // =======================================================================
    nodes.editBtn.addEventListener('click', () => toggleInputs(false));

    nodes.saveBtn.addEventListener('click', async () => {
        if (!isEditMode || !currentId) return;

        for (const field of payload.fields || []) {
            if (field.required && !String(payload.values[field.key] ?? '').trim()) {
                alert(`Заполните обязательное поле: «${field.title}»`);
                nodes.metaFields
                    .querySelector(`[data-field-key="${field.key}"]`)
                    ?.focus();
                return;
            }
        }

        const relationIds = payload.relations
            .map(r => Number(r.id))
            .filter(id => Number.isInteger(id) && id > 0);

        const result = await apiRequest(urls.save_template, {
            method: 'POST',
            body: JSON.stringify({
                object_type:  currentType,
                object_id:    currentId,
                values:       payload.values,
                rows:         payload.rows,
                relation_ids: relationIds,
            }),
        });
        if (!result) return;

        // Обновляем кеш отправленными данными — без повторного запроса
        const entry = getEntry(currentType, currentId);
        entry.values    = JSON.parse(JSON.stringify(payload.values));
        entry.rows      = JSON.parse(JSON.stringify(payload.rows));
        entry.relations = JSON.parse(JSON.stringify(payload.relations));
        if (result.panel_title) entry.panel_title = result.panel_title;

        if (result.trees) renderTrees(result.trees);

        alert('Сохранено успешно!');
        isEditMode = false;

        highlightTreeNode(currentType, currentId);
        selectItem(currentType, currentId);   // синхронно, из кеша
    });

    nodes.deleteBtn.addEventListener('click', async () => {
        if (!currentId
            || !confirm(`Удалить ${nodes.title.firstChild.textContent.trim()}?`)) {
            return;
        }

        // Ищем соседа до удаления
        const activePanel = nodes.treePanel.querySelector('.pm-tree-panel.active')
            || nodes.treePanel;
        const tabNodes = Array.from(activePanel.querySelectorAll('.pm-tree-node'));
        const currentIndex = tabNodes.findIndex(n =>
            n.dataset.type === currentType
            && String(n.dataset.id) === String(currentId)
        );

        let nextNodeInfo = null;
        if (tabNodes.length > 1) {
            const nextEl = tabNodes[currentIndex + 1] || tabNodes[currentIndex - 1];
            if (nextEl) nextNodeInfo = { type: nextEl.dataset.type, id: Number(nextEl.dataset.id) };
        }

        const result = await apiRequest(urls.delete_template, {
            method: 'POST',
            body: JSON.stringify({
                object_type: currentType,
                object_id:   currentId,
            }),
        });
        if (!result) return;

        // Чистим кеш
        delete bucket(currentType)[currentId];

        if (result.trees) renderTrees(result.trees);

        isEditMode = false;

        if (nextNodeInfo) {
            // Данные соседа, возможно, ещё не загружены — ensureLoaded сам подтянет
            const ok = await ensureLoaded(nextNodeInfo.type, nextNodeInfo.id);
            if (!ok) { resetInterface(); return; }
            highlightTreeNode(nextNodeInfo.type, nextNodeInfo.id);
            selectItem(nextNodeInfo.type, nextNodeInfo.id);
        } else {
            resetInterface();
        }
    });

    // =======================================================================
    // 10. Рендер полей метаданных (без изменений по смыслу)
    // =======================================================================
    function renderMetaFields() {
        nodes.metaFields.innerHTML = '';
        const fields = payload.fields || [];

        const auditPairs = { created_by_id: 'created_at', updated_by_id: 'updated_at' };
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
            label.textContent = field.required
                ? `${field.title} *:` : `${field.title}:`;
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
        const val = payload.values[field.key] ?? '';

        if (field.type === 'enum' || field.type === 'fk') {
            const select = document.createElement('select');
            select.className = 'form-control';
            select.dataset.fieldKey = field.key;
            select.disabled = !isEditMode;
            select.innerHTML = '<option value="">— Не выбрано —</option>';

            getFilteredOptions(field, allFields).forEach(opt => {
                const option = document.createElement('option');
                option.value = opt.value;
                option.textContent = opt.label;
                if (String(opt.value) === String(val)) option.selected = true;
                select.appendChild(option);
            });

            select.addEventListener('change', (e) => {
                payload.values[field.key] = e.target.value;

                if (field.affects?.field) {
                    const childKey = field.affects.field;
                    payload.values[childKey] = '';

                    const childSelect = nodes.metaFields.querySelector(
                        `select[data-field-key="${childKey}"]`
                    );
                    const childField = allFields.find(f => f.key === childKey);
                    if (childSelect && childField) {
                        childSelect.innerHTML = '<option value="">— Не выбрано —</option>';
                        getFilteredOptions(childField, allFields).forEach(opt => {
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
        input.type = field.type === 'integer' ? 'number'
                   : (field.type === 'date' ? 'date' : 'text');
        if (field.min !== undefined) input.min = field.min;
        input.value = val;
        input.addEventListener('input', (e) => {
            payload.values[field.key] = e.target.value;
        });
        return input;
    }

    function getFilteredOptions(field, allFields) {
        const baseOptions = field.options || [];
        if (!field.depends_on) return baseOptions;

        const parentField = allFields.find(f => f.key === field.depends_on);
        const parentValue = payload.values[field.depends_on];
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
    // 11. Рендер таблиц
    // =======================================================================
    function renderPassportTable() {
        renderUnifiedTable({
            container: nodes.passportWrap,
            columns:   payload.table_schemas.passport,
            items:     payload.rows,
            emptyText: 'Операций в паспорте пока нет.',
            onAddRow: (idx) => {
                payload.rows.splice(idx + 1, 0, { operation: '', content: '', norm: 'Соотв' });
                renderPassportTable();
            },
            onDeleteRow: (idx) => {
                payload.rows.splice(idx, 1);
                renderPassportTable();
            },
            renderCell: (row, col, idx) => {
                if (col.key === 'order') return document.createTextNode(String(idx + 1));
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
            items:     payload.relations,
            emptyText: currentType === 'device'
                ? 'В состав прибора пока не добавлены компоненты.'
                : 'Компонент пока не входит ни в один прибор.',
            onAddRow: (idx) => {
                payload.relations.splice(idx + 1, 0, { id: '' });
                renderRelationsTable();
            },
            onDeleteRow: (idx) => {
                payload.relations.splice(idx, 1);
                renderRelationsTable();
            },
            renderCell: (row, col, idx) => {
                if (col.key === 'order') return document.createTextNode(String(idx + 1));

                if (col.type === 'select') {
                    const select = document.createElement('select');
                    select.disabled = !isEditMode;
                    select.className = 'pm-select';
                    select.innerHTML = '<option value="">— Выберите —</option>';

                    const selectedIds = payload.relations.map(r => String(r.id)).filter(Boolean);
                    const grouped = {};

                    available.forEach(item => {
                        if (selectedIds.includes(String(item.id))
                            && String(item.id) !== String(row.id)) return;
                        const cat = item.category_display    || 'Без категории';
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
                        payload.relations[idx] = chosen ? { ...chosen } : { id: '' };

                        const tr = select.closest('tr');
                        const catColIdx = payload.table_schemas[schemaKey].findIndex(
                            c => c.key === 'category_display'
                        );
                        if (tr && catColIdx !== -1) {
                            tr.children[catColIdx].textContent = chosen?.category_display || '—';
                        }

                        const newSelected = new Set(
                            payload.relations.map(r => String(r.id)).filter(Boolean)
                        );
                        nodes.relationsWrap.querySelectorAll('select.pm-select').forEach(other => {
                            const cur = other.value;
                            other.querySelectorAll('option').forEach(opt => {
                                if (!opt.value) return;
                                opt.hidden = newSelected.has(opt.value) && opt.value !== cur;
                            });
                        });
                    });
                    return select;
                }

                return document.createTextNode(row[col.key] || '—');
            },
        });
    }

    function createTextControl(row, col) {
        const isMultiline = ['operation', 'content'].includes(col.key);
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

            if (isEditMode) {
                const lastTd = tr.lastElementChild;
                if (lastTd) {
                    const wrap = document.createElement('div');
                    wrap.className = 'table-row-actions-btn';
                    wrap.innerHTML = `
                        <button type="button" class="row-actions-btn--add" title="Добавить">+</button>
                        <button type="button" class="row-actions-btn--del" title="Удалить">×</button>
                    `;
                    wrap.querySelector('.row-actions-btn--add')
                        .addEventListener('click', () => onAddRow(idx));
                    wrap.querySelector('.row-actions-btn--del')
                        .addEventListener('click', () => onDeleteRow(idx));
                    lastTd.appendChild(wrap);
                }
            }
            tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        container.appendChild(table);
    }

    // =======================================================================
    // 12. Модалка создания (сеть — только для создания объекта)
    // =======================================================================
    nodes.addDeviceBtn.addEventListener('click', () => openCreateModal('device'));
    nodes.addCompBtn.addEventListener('click', () => openCreateModal('component'));
    nodes.createCancel.addEventListener('click', () => nodes.createModal.close());

    async function openCreateModal(type) {
        if (isEditMode && !confirm('Текущие изменения не сохранены. Продолжить?')) return;

        // Откатываем несохранённые правки: перерисовываем текущий объект из кеша
        if (isEditMode && currentId) {
            isEditMode = false;
            selectItem(currentType, currentId);
        } else {
            toggleInputs(true);
        }

        // Схему полей для типа берём из кеша, если уже что-то загружали;
        // иначе — один get_schema
        if (!pageData.schemas[type] || !pageData.schemas[type].length) {
            const data = await apiRequest(`${urls.get_schema}?type=${type}`);
            if (!data) return;
            pageData.schemas[type]  = data.fields || [];
            pageData.sources        = data.sources || pageData.sources;
        }

        createObjType = type;
        createValues  = {};
        createSchema  = pageData.schemas[type];
        createSources = pageData.sources;

        nodes.createTitle.textContent = type === 'device'
            ? 'Создание прибора' : 'Создание компонента';

        renderCreateFields();
        nodes.createModal.showModal();
    }

    function renderCreateFields() {
        nodes.createFields.innerHTML = '';
        createSchema.forEach(field => {
            if (field.target === 'PassportTemplate') return;

            const group = document.createElement('div');
            group.className = 'field-group';

            const label = document.createElement('label');
            label.textContent = field.required
                ? `${field.title} *:` : `${field.title}:`;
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
                    const sourceName  = parentField?.affects?.source_map;
                    const map         = createSources[sourceName] || {};
                    const allowed     = map[parentVal] || [];
                    const allowedValues = allowed.map(a =>
                        Array.isArray(a) ? a[0] : (a.value || a)
                    );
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
                    renderCreateFields();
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
                values:      createValues,
            }),
        });
        if (!result) return;

        nodes.createModal.close();
        isEditMode = false;

        if (result.trees) renderTrees(result.trees);

        // Новый объект в кеше ещё отсутствует — ensureLoaded сам подтянет
        const ok = await ensureLoaded(createObjType, result.object_id);
        if (!ok) return;

        highlightTreeNode(createObjType, result.object_id);
        selectItem(createObjType, result.object_id);
    });

    // =======================================================================
    // 13. Предупреждение при закрытии
    // =======================================================================
    window.addEventListener('beforeunload', (e) => {
        if (isEditMode) {
            e.preventDefault();
            e.returnValue = '';
        }
    });

    // =======================================================================
    // 14. Инициализация
    // =======================================================================
    updateActionsState();
});