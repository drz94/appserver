document.addEventListener('DOMContentLoaded', function () {

    // =======================================================================
    // 1. DOM nodes
    // =======================================================================
    const nodes = {
        treePanel:   document.querySelector('.devices-panel'),
        welcome:     document.getElementById('welcomeMessage'),
        constructor: document.getElementById('passport-constructor-container'),
        title:       document.getElementById('device-config-form-title'),
        tableHolder: document.getElementById('table-holder'),
        baseFields:  document.getElementById('base-fields-holder'),
        csrf:        document.querySelector('[name=csrfmiddlewaretoken]'),

        actions:   document.getElementById('dynamic-actions-container'),
        editBtn:   document.getElementById('editBtn'),
        saveBtn:   document.getElementById('saveBtn'),
        deleteBtn: document.getElementById('deleteBtn'),
    };

    // =======================================================================
    // 2. State
    // =======================================================================
    let currentObjectId         = null;
    let currentObjectType       = null;
    let isEditMode              = false;
    let currentRowsData         = [];
    let currentTemplateId       = null;
    let currentMeta             = {};
    let currentDeviceComponents = [];
    let currentComponentUsage   = [];

    // =======================================================================
    // 3. Helpers
    // =======================================================================
    async function apiRequest(url, data) {
        document.body.style.cursor = 'wait';
        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken':  nodes.csrf.value,
                },
                body: JSON.stringify(data),
            });
            if (!response.ok) throw new Error(`Ошибка сервера: ${response.status}`);
            return await response.json();
        } catch (err) {
            alert(err.message);
            return null;
        } finally {
            document.body.style.cursor = 'default';
        }
    }

    function escapeHtml(str) {
        if (str == null) return '';
        return String(str)
            .replace(/&/g,  '&amp;')
            .replace(/</g,  '&lt;')
            .replace(/>/g,  '&gt;')
            .replace(/"/g,  '&quot;')
            .replace(/'/g,  '&#39;');
    }

    // =======================================================================
    // 4. Reset
    // =======================================================================
    function resetInterface() {
        currentObjectId         = null;
        currentObjectType       = null;
        currentTemplateId       = null;
        isEditMode              = false;
        currentRowsData         = [];
        currentDeviceComponents = [];
        currentComponentUsage   = [];

        nodes.constructor.style.display    = 'none';
        nodes.actions.style.visibility     = 'hidden';
        nodes.welcome.style.display        = 'block';
        nodes.title.firstChild.textContent = "Начало работы";
        nodes.tableHolder.innerHTML        = '';
        nodes.baseFields.innerHTML         = '';

        if (nodes.treePanel) {
            nodes.treePanel.querySelectorAll('.js-tree-target')
                .forEach(i => i.classList.remove('active'));
        }
    }

    // =======================================================================
    // 5. Edit-mode toggle
    // =======================================================================
    function toggleEditMode(disabled) {
        isEditMode = !disabled;

        nodes.editBtn.disabled   = !disabled;
        nodes.saveBtn.disabled   = disabled;
        nodes.deleteBtn.disabled = !disabled;

        if (isEditMode && currentRowsData.length === 0) {
            currentRowsData.push({ operation: '', content: '', norm: 'Соотв' });
        }

        renderMeta();
        renderTable();
    }

    // =======================================================================
    // 6. Meta fields
    // =======================================================================
    function renderMeta() {
        nodes.baseFields.innerHTML = '';
        renderMetaFields(currentMeta || {}, nodes.baseFields);
    }

    function renderMetaFields(meta, targetContainer) {
        if (!meta || !targetContainer) return;

        const isDevice       = meta.obj_type === 'device';
        const schema         = meta.schema || {};
        const objSchema      = isDevice ? (schema.device || {}) : (schema.component || {});
        const passportSchema = schema.passport || {};

        const getLabel = (objOrPassport, field, fallback) => {
            const s = objOrPassport[field];
            return s && s.verbose_name ? s.verbose_name : fallback;
        };

        const getChoices = (objOrPassport, field) => {
            const s = objOrPassport[field];
            return s && s.choices ? s.choices : [];
        };

        const tmpl    = document.getElementById('tmpl-meta-block-container');
        const wrapper = tmpl.content.cloneNode(true);

        const appendFieldToHolder = (holderSelector, fieldName, value, choicesList, key, extraClass = '') => {
            const holder = wrapper.querySelector(holderSelector);
            if (!holder) return;

            if (choicesList.length > 0) {
                const select = document.createElement('select');
                select.className = `meta-input ${extraClass}`;
                select.setAttribute('data-key', key || fieldName);
                if (!isEditMode) select.setAttribute('disabled', 'disabled');
                select.innerHTML = choicesList.map(c =>
                    `<option value="${c.value}" ${String(value) === String(c.value) ? 'selected' : ''}>${escapeHtml(c.label)}</option>`
                ).join('');
                holder.appendChild(select);
            } else {
                const input = document.createElement('input');
                input.type      = 'text';
                input.className = `meta-input ${extraClass}`;
                input.setAttribute('data-key', key || fieldName);
                input.value = value || '';
                if (!isEditMode) input.setAttribute('disabled', 'disabled');
                holder.appendChild(input);
            }
        };

        // Labels
        wrapper.querySelector('.js-label-name').innerHTML =
            `${getLabel(objSchema, isDevice ? 'device_key' : 'name', 'Наименование')} <span style="color:#e74c3c;">*</span>:`;
        wrapper.querySelector('.js-label-name-full').textContent = getLabel(objSchema, 'name_full', 'Децимальный номер');
        wrapper.querySelector('.js-label-type').textContent = getLabel(objSchema, isDevice ? 'device_type' : 'component_type', 'Тип');
        wrapper.querySelector('.js-label-title').textContent = getLabel(passportSchema, 'title', 'Заголовок паспорта');
        wrapper.querySelector('.js-label-version').textContent = getLabel(passportSchema, 'version', 'Версия');
        wrapper.querySelector('.js-label-created-by').textContent = getLabel(passportSchema, 'created_by', 'Разработал');
        wrapper.querySelector('.js-label-updated-by').textContent = getLabel(passportSchema, 'updated_by', 'Внёс изменения');

        // Pre-rendered inputs
        const setInputValue = (key, val) => {
            const el = wrapper.querySelector(`[data-key="${key}"]`);
            if (!el) return;
            el.value = val || '';
            if (isEditMode) el.removeAttribute('disabled');
            else            el.setAttribute('disabled', 'disabled');
        };

        setInputValue('type_name',      meta.name);
        setInputValue('type_name_full', meta.name_full);
        setInputValue('title',          meta.title);
        setInputValue('version',        meta.version || 1);
        setInputValue('created_date',   meta.created_date);
        setInputValue('updated_date',   meta.updated_date);

        // Type (dynamic select)
        const typeFieldName = isDevice ? 'device_type' : 'component_type';
        appendFieldToHolder(
            '.js-field-type-holder',
            typeFieldName,
            meta[typeFieldName] || '',
            getChoices(objSchema, typeFieldName),
            'type_device_type'
        );

        // Category (component only)
        if (!isDevice) {
            const catWrapper = wrapper.querySelector('.js-meta-category-wrapper');
            if (catWrapper) {
                catWrapper.style.display = 'flex';
                catWrapper.querySelector('.js-label-category').textContent =
                    getLabel(objSchema, 'category', 'Категория');
                appendFieldToHolder(
                    '.js-field-category-holder',
                    'category',
                    meta.category,
                    getChoices(objSchema, 'category'),
                    'type_category'
                );
            }
            // НЕТ блока "Применяемость" — она теперь в нижней таблице
        }

        // Employees
        const fillEmployeeSelect = (selector, employees, currentId) => {
            const selectEl = wrapper.querySelector(selector);
            if (!selectEl) return;
            let optionsHtml = '<option value="">— выберите —</option>';
            optionsHtml += (employees || []).map(e =>
                `<option value="${e.id}" ${String(currentId) === String(e.id) ? 'selected' : ''}>${escapeHtml(e.full_name)}</option>`
            ).join('');
            selectEl.innerHTML = optionsHtml;
            if (isEditMode) selectEl.removeAttribute('disabled');
            else            selectEl.setAttribute('disabled', 'disabled');
        };

        fillEmployeeSelect('.js-created-by-select', meta.employees_all_technologist, meta.created_by_id);
        fillEmployeeSelect('.js-updated-by-select', meta.employees_technologist,     meta.updated_by_id);

        targetContainer.appendChild(wrapper);
    }

    // =======================================================================
    // 7. Operations table
    // =======================================================================
    function renderTable() {
        if (currentRowsData.length === 0 && !isEditMode) {
            nodes.tableHolder.innerHTML = '<p class="text-muted" style="padding:15px;">Операций в паспорте пока нет.</p>';
            return;
        }

        const tableTmpl  = document.getElementById('tmpl-passport-table-container');
        const tableClone = tableTmpl.content.cloneNode(true);
        const tbody      = tableClone.querySelector('.js-rows-container');

        const rowTmplId = isEditMode ? 'tmpl-editable-row' : 'tmpl-view-row';
        const rowTmpl   = document.getElementById(rowTmplId);

        currentRowsData.forEach((row, index) => {
            const rowClone = rowTmpl.content.cloneNode(true);

            if (isEditMode) {
                const tr = rowClone.querySelector('.editable-row');
                if (tr) tr.setAttribute('data-index', index);

                const numCell = rowClone.querySelector('.col-num');
                if (numCell) numCell.textContent = index + 1;

                const opInput   = rowClone.querySelector('.operation-input');
                const cntInput  = rowClone.querySelector('.content-input');
                const normInput = rowClone.querySelector('.norm-input');
                const addBtn    = rowClone.querySelector('.add-row-btn');
                const delBtn    = rowClone.querySelector('.delete-row-btn');

                if (opInput)   opInput.value   = row.operation || '';
                if (cntInput)  cntInput.value  = row.content   || '';
                if (normInput) normInput.value = row.norm      || 'Соотв';
                if (addBtn)    addBtn.setAttribute('data-index', index);
                if (delBtn)    delBtn.setAttribute('data-index', index);
            } else {
                const tds = rowClone.querySelectorAll('td');
                if (tds.length >= 4) {
                    tds[0].textContent = index + 1;
                    tds[1].textContent = row.operation || '';
                    tds[2].textContent = row.content || '—';
                    tds[3].textContent = row.norm || 'Соотв';
                }
            }
            tbody.appendChild(rowClone);
        });

        nodes.tableHolder.innerHTML = '';
        nodes.tableHolder.appendChild(tableClone);

        // Bottom relations table
        generateRelationsTable();

        // Listeners
        if (isEditMode) {
            initTableListeners();
            initRelationsListeners();
        }
    }

    // =======================================================================
    // 8. Relations table (unified)
    // =======================================================================
    function generateRelationsTable() {
        const isDevice = currentObjectType === 'device';

        const availableItems = isDevice
            ? (currentMeta.all_available_components || [])
            : (currentMeta.all_available_devices || []);

        const currentRelations = isDevice
            ? currentDeviceComponents
            : currentComponentUsage;

        const compTmpl  = document.getElementById('tmpl-relations-table-container');
        const compClone = compTmpl.content.cloneNode(true);

        // Title
        const titleEl = compClone.querySelector('.js-relations-title');
        if (titleEl) {
            titleEl.textContent = isDevice
                ? "Состав прибора (входящие компоненты)"
                : "Применяемость компонента (в каких приборах используется)";
        }

        // Column headers
        const colType = compClone.querySelector('.js-relations-col-type');
        const colName = compClone.querySelector('.js-relations-col-name');
        if (colType) colType.textContent = isDevice ? 'Тип компонента' : 'Тип прибора';
        if (colName) colName.textContent = isDevice ? 'Компонент' : 'Прибор';

        const tbody = compClone.querySelector('.js-relations-rows-container');

        if (currentRelations.length === 0) {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td colspan="4" class="text-muted" style="padding:15px; text-align:center;">
                    ${isDevice
                        ? 'Компоненты не привязаны к сборке.'
                        : 'Компонент пока не применяется ни в одном приборе.'}
                </td>
            `;
            tbody.appendChild(tr);
        } else {
            const rowTmplId = isEditMode ? 'tmpl-editable-relation-row' : 'tmpl-view-relation-row';
            const rowTmpl   = document.getElementById(rowTmplId);

            currentRelations.forEach((targetId, index) => {
                const rowClone = rowTmpl.content.cloneNode(true);
                const itemData = availableItems.find(x => String(x.id) === String(targetId));

                let typeLabel = "—";
                if (itemData) {
                    if (isDevice) {
                        typeLabel = itemData.category === 'optics' ? 'Оптика' : 'Сборочная единица';
                    } else {
                        const choice = (currentMeta.schema?.device?.device_type?.choices || [])
                            .find(c => c.value === itemData.device_type);
                        typeLabel = choice ? choice.label : (itemData.device_type || '—');
                    }
                }

                if (isEditMode) {
                    const tr = rowClone.querySelector('.editable-row-relation');
                    if (tr) tr.setAttribute('data-index', index);

                    const numCell = rowClone.querySelector('.col-num');
                    if (numCell) numCell.textContent = index + 1;

                    const typeCell = rowClone.querySelector('.js-relation-type-label');
                    if (typeCell) typeCell.textContent = typeLabel;

                    const addBtn = rowClone.querySelector('.add-relation-btn');
                    if (addBtn) addBtn.setAttribute('data-index', index);

                    const delBtn = rowClone.querySelector('.delete-relation-btn');
                    if (delBtn) delBtn.setAttribute('data-index', index);

                    const select = rowClone.querySelector('.relation-item-select');
                    if (select) {
                        select.innerHTML = availableItems.map(x => {
                            const nameStr = isDevice
                                ? `${x.name} ${x.name_full ? `(${x.name_full})` : ''}`
                                : `${x.device_key} (${x.name || 'Без имени'})`;
                            return `<option value="${x.id}" ${String(x.id) === String(targetId) ? 'selected' : ''}>${escapeHtml(nameStr)}</option>`;
                        }).join('');
                    }
                } else {
                    const tds = rowClone.querySelectorAll('td');
                    if (tds.length >= 3) {
                        const itemName = itemData
                            ? (isDevice
                                ? `${itemData.name} ${itemData.name_full ? `(${itemData.name_full})` : ''}`
                                : itemData.device_key)
                            : 'Неизвестное изделие';
                        tds[0].textContent = index + 1;
                        tds[1].textContent = typeLabel;
                        tds[2].textContent = itemName;
                    }
                }
                tbody.appendChild(rowClone);
            });
        }

        // НЕТ кнопки "+ Добавить в состав" — только +/× в строках
        nodes.tableHolder.appendChild(compClone);
    }

    // =======================================================================
    // 9. Table listeners (operations)
    // =======================================================================
    function initTableListeners() {
        const table = nodes.tableHolder.querySelector('.passport-table');
        if (!table) return;

        function autoResizeTextarea(textarea) {
            if (!textarea || textarea.tagName !== 'TEXTAREA') return;
            textarea.style.height = 'auto';
            textarea.style.height = textarea.scrollHeight + 'px';
        }

        table.addEventListener('input', (e) => {
            const input = e.target.closest('.row-input');
            if (!input) return;
            const tr = input.closest('tr');
            if (!tr) return;
            const index = parseInt(tr.getAttribute('data-index'), 10);
            if (input.classList.contains('operation-input')) currentRowsData[index].operation = input.value;
            if (input.classList.contains('content-input'))   currentRowsData[index].content   = input.value;
            if (input.classList.contains('norm-input'))      currentRowsData[index].norm      = input.value;
            if (input.tagName === 'TEXTAREA') autoResizeTextarea(input);
        });

        table.querySelectorAll('textarea.row-input').forEach(t => setTimeout(() => autoResizeTextarea(t), 0));

        table.addEventListener('click', (e) => {
            const delBtn = e.target.closest('.delete-row-btn');
            if (delBtn) {
                if (currentRowsData.length <= 1) {
                    alert("В паспорте должна оставаться минимум одна операция!");
                    return;
                }
                const index = parseInt(delBtn.getAttribute('data-index'), 10);
                currentRowsData.splice(index, 1);
                renderTable();
                return;
            }
            const addBtn = e.target.closest('.add-row-btn');
            if (addBtn) {
                const index = parseInt(addBtn.getAttribute('data-index'), 10);
                currentRowsData.splice(index + 1, 0, { operation: '', content: '', norm: 'Соотв' });
                renderTable();
            }
        });
    }

    // =======================================================================
    // 10. Relations listeners
    // =======================================================================
    function initRelationsListeners() {
        const relTable = document.getElementById('relations-table');
        if (!relTable) return;

        const isDevice = currentObjectType === 'device';

        const getRelations = () => isDevice ? currentDeviceComponents : currentComponentUsage;
        const setRelations = (arr) => {
            if (isDevice) currentDeviceComponents = arr;
            else          currentComponentUsage   = arr;
        };

        // change select
        relTable.addEventListener('change', (e) => {
            if (e.target.classList.contains('relation-item-select')) {
                const index    = parseInt(e.target.closest('tr').getAttribute('data-index'), 10);
                const targetId = parseInt(e.target.value, 10);
                const arr = getRelations();
                arr[index] = targetId;
                setRelations(arr);
                renderTable();
            }
        });

        // add / delete in row
        relTable.addEventListener('click', (e) => {
            const addBtn = e.target.closest('.add-relation-btn');
            if (addBtn) {
                const index = parseInt(addBtn.getAttribute('data-index'), 10);
                const available = isDevice
                    ? (currentMeta.all_available_components || [])
                    : (currentMeta.all_available_devices || []);
                if (available.length === 0) {
                    alert('Нет доступных изделий');
                    return;
                }
                const arr = getRelations();
                arr.splice(index + 1, 0, available[0].id);
                setRelations(arr);
                renderTable();
                return;
            }

            const delBtn = e.target.closest('.delete-relation-btn');
            if (delBtn) {
                const index = parseInt(delBtn.getAttribute('data-index'), 10);
                const arr = getRelations();
                arr.splice(index, 1);
                setRelations(arr);
                renderTable();
            }
        });
    }

    // =======================================================================
    // 11. selectTemplate
    // =======================================================================
    function selectTemplate(item) {
        if (!item) return;
        currentObjectType = item.getAttribute('data-type');
        currentObjectId   = item.getAttribute('data-id');
        if (!currentObjectId) return;

        nodes.welcome.style.display     = 'none';
        nodes.constructor.style.display = 'block';
        nodes.actions.style.visibility  = 'visible';
        nodes.tableHolder.innerHTML = '<p style="padding:15px;">Загрузка...</p>';

        toggleEditMode(true);

        const paramName = currentObjectType === 'device'
            ? 'device_template_id'
            : 'component_template_id';

        fetch(`template-rows/?${paramName}=${currentObjectId}`)
            .then(r => {
                if (!r.ok) throw new Error(`Ошибка: ${r.status}`);
                return r.json();
            })
            .then(data => {
                if (!data.success) {
                    nodes.tableHolder.innerHTML = 'Ошибка загрузки.';
                    return;
                }
                nodes.title.firstChild.textContent = data.title || 'Паспорт';
                currentTemplateId = data.template_id || null;
                currentMeta       = data.meta || {};

                nodes.baseFields.innerHTML = '';
                renderMetaFields(data.meta, nodes.baseFields);

                nodes.deleteBtn.disabled = false;
                currentRowsData = data.rows || [];

                if (currentObjectType === 'device') {
                    currentDeviceComponents = data.meta.current_components || [];
                } else {
                    currentComponentUsage = data.meta.current_device_usage_ids || [];
                }

                renderTable();
            })
            .catch(err => {
                console.error(err);
                nodes.tableHolder.innerHTML = `<p style="color:red; padding:15px;">${err.message}</p>`;
            });
    }

    // =======================================================================
    // 12. Tree click
    // =======================================================================
    if (nodes.treePanel) {
        nodes.treePanel.addEventListener('click', (e) => {
            const item = e.target.closest('.js-tree-target');
            if (!item) return;
            if (isEditMode && !item.classList.contains('active')) {
                if (!confirm("Изменения не сохранены")) return;
            }
            nodes.treePanel.querySelectorAll('.js-tree-target').forEach(i => i.classList.remove('active'));
            item.classList.add('active');
            selectTemplate(item);
        });
    }

    // =======================================================================
    // 13. Action buttons
    // =======================================================================
    nodes.editBtn.addEventListener('click', () => {
        if (!currentObjectId) return;
        toggleEditMode(false);
    });

    nodes.saveBtn.addEventListener('click', async () => {
        if (!isEditMode || !currentObjectId) return;
        if (currentRowsData.length > 0 && !currentRowsData[0].operation.trim()) {
            alert("Первая операция не может быть пустой!");
            return;
        }

        const metaData = collectMetaFromInputs();
        if (!metaData.type_name || !metaData.type_name.trim()) {
            alert(currentObjectType === 'device'
                ? "Заполните: Наименование прибора!"
                : "Заполните: Наименование компонента!");
            const nameInput = nodes.baseFields.querySelector('[data-key="type_name"]');
            if (nameInput) nameInput.focus();
            return;
        }

        if (currentObjectId === 'new') {
            const createUrl = currentObjectType === 'device' ? 'create-device/' : 'create-component/';
            const createPayload = currentObjectType === 'device'
                ? { device_key: metaData.type_name.trim(), name: metaData.type_name.trim() }
                : { name: metaData.type_name.trim() };

            const createResult = await apiRequest(createUrl, createPayload);
            if (!createResult || !createResult.success) {
                alert(createResult && createResult.error ? createResult.error : 'Ошибка создания.');
                return;
            }
            currentObjectId   = currentObjectType === 'device' ? createResult.device_id : createResult.component_id;
            currentTemplateId = createResult.template_id;
        }

        const metaResult = await apiRequest('save-template-meta/', {
            object_id: currentObjectId,
            object_type: currentObjectType,
            template_id: currentTemplateId,
            meta: metaData,
        });
        if (!metaResult || !metaResult.success) {
            alert('Не удалось сохранить шапку.');
            return;
        }
        if (metaResult.template_id) currentTemplateId = metaResult.template_id;

        const rowsResult = await apiRequest('save-template-rows/', {
            object_id: currentObjectId,
            object_type: currentObjectType,
            template_id: currentTemplateId,
            rows: currentRowsData,
        });

        if (rowsResult && rowsResult.success) {
            if (currentObjectType === 'device') {
                await apiRequest('save-device-components/', {
                    device_id: currentObjectId,
                    component_ids: currentDeviceComponents,
                });
            } else {
                await apiRequest('save-component-usage/', {
                    component_id: currentObjectId,
                    device_ids: currentComponentUsage,
                });
            }
            currentMeta = { ...currentMeta, ...metaData };
            alert('Успешно сохранено.');
            toggleEditMode(true);
            location.reload();
        }
    });

    nodes.deleteBtn.addEventListener('click', async () => {
        const msg = currentObjectType === 'device'
            ? 'Удалить прибор и паспорт полностью?'
            : 'Удалить компонент и паспорт полностью?';
        if (!currentObjectId || !confirm(msg)) return;

        const result = await apiRequest('delete-template/', {
            object_id: currentObjectId,
            object_type: currentObjectType,
        });
        if (result && result.success) {
            alert('Удалено.');
            resetInterface();
            location.reload();
        }
    });

    // =======================================================================
    // 14. collectMeta
    // =======================================================================
    function collectMetaFromInputs() {
        const result = { ...currentMeta };
        nodes.baseFields.querySelectorAll('.meta-input[data-key]').forEach(inp => {
            const key = inp.getAttribute('data-key');
            const val = inp.value;
            if (key === 'version' || key.endsWith('_id')) {
                result[key] = val ? parseInt(val, 10) : null;
            } else {
                result[key] = val;
            }
        });
        return result;
    }

    // =======================================================================
    // 15. Create handlers
    // =======================================================================
    document.getElementById('addDevicePassportBtn').addEventListener('click', () => {
        if (isEditMode && !confirm("Изменения не сохранены. Продолжить?")) return;

        currentObjectType       = 'device';
        currentObjectId         = 'new';
        currentTemplateId       = null;
        currentDeviceComponents = [];
        currentComponentUsage   = [];

        const schemas = window.GLOBAL_SCHEMAS || {};

        currentMeta = {
            obj_type: 'device',
            obj_id: null,
            name: '',
            name_full: '',
            device_type: '1axis',
            title: 'Технологический паспорт сборки',
            version: 1,
            schema: { device: schemas.device, passport: schemas.passport },
            employees_all_technologist: schemas.employees_all_technologist || [],
            employees_technologist: schemas.employees_technologist || [],
            all_available_components: schemas.all_available_components || [],
        };

        currentRowsData = [{ operation: 'Входной контроль', content: 'Проверка комплектации', norm: 'Соотв' }];

        nodes.welcome.style.display     = 'none';
        nodes.constructor.style.display = 'block';
        nodes.actions.style.visibility  = 'visible';
        nodes.title.firstChild.textContent = "Новый паспорт прибора";

        toggleEditMode(false);
    });

    document.getElementById('addCompPassportBtn').addEventListener('click', () => {
        if (isEditMode && !confirm("Изменения не сохранены. Продолжить?")) return;

        currentObjectType       = 'component';
        currentObjectId         = 'new';
        currentTemplateId       = null;
        currentDeviceComponents = [];
        currentComponentUsage   = [];

        const schemas = window.GLOBAL_SCHEMAS || {};
        const defaultCategory = 'units';
        const rawTypes = (schemas.component_types_by_category || {})[defaultCategory] || [];
        const initialTypes = rawTypes.map(t => ({ value: t[0], label: t[1] }));

        currentMeta = {
            obj_type: 'component',
            obj_id: null,
            name: '',
            name_full: '',
            category: defaultCategory,
            component_type: initialTypes.length > 0 ? initialTypes[0].value : '',
            title: 'Технологический паспорт изготовления',
            version: 1,
            schema: { component: schemas.component, passport: schemas.passport },
            employees_all_technologist: schemas.employees_all_technologist || [],
            employees_technologist: schemas.employees_technologist || [],
            all_component_types: Object.keys(schemas.component_type_category || {}).map(code => {
                const label = (schemas.component?.component_type?.choices || [])
                    .find(c => c.value === code)?.label || code;
                return { value: code, label, category: schemas.component_type_category[code] };
            }),
            all_available_devices: schemas.all_available_devices || [],
        };

        currentRowsData = [{ operation: 'Входной контроль', content: 'Проверка внешнего вида', norm: 'Соотв' }];

        nodes.welcome.style.display     = 'none';
        nodes.constructor.style.display = 'block';
        nodes.actions.style.visibility  = 'visible';
        nodes.title.firstChild.textContent = "Новый паспорт компонента";

        toggleEditMode(false);
    });

    // =======================================================================
    // 16. Category → component-type cascade
    // =======================================================================
    nodes.baseFields.addEventListener('change', (e) => {
        if (e.target.matches('[data-key="type_category"]')) {
            const newCat = e.target.value;
            const filtered = (currentMeta.all_component_types || []).filter(t => t.category === newCat);
            const typeSelect = nodes.baseFields.querySelector('[data-key="type_device_type"]');
            if (typeSelect) {
                if (filtered.length > 0) {
                    typeSelect.innerHTML = filtered.map(t =>
                        `<option value="${t.value}">${escapeHtml(t.label)}</option>`
                    ).join('');
                    currentMeta.component_type = filtered[0].value;
                } else {
                    typeSelect.innerHTML = '<option value="">— нет типов —</option>';
                    currentMeta.component_type = '';
                }
            }
        }
    });

    // =======================================================================
    // 17. Warn on unload
    // =======================================================================
    window.addEventListener('beforeunload', (e) => {
        if (isEditMode) {
            e.preventDefault();
            e.returnValue = '';
        }
    });
});