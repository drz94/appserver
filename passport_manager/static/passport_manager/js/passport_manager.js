document.addEventListener('DOMContentLoaded', function () {

    // ---------- 1. Все DOM-узлы в одном месте ----------
    const nodes = {
        treePanel:       document.querySelector('.devices-panel'),
        welcome:         document.getElementById('welcomeMessage'),
        constructor:     document.getElementById('passport-constructor-container'),
        title:           document.getElementById('device-config-form-title'),
        tableHolder:     document.getElementById('table-holder'),
        baseFields:      document.getElementById('base-fields-holder'),
        signatures:      document.getElementById('signatures-holder'),
        csrf:            document.querySelector('[name=csrfmiddlewaretoken]'),

        actions:         document.getElementById('dynamic-actions-container'),
        editBtn:         document.getElementById('editBtn'),
        saveBtn:         document.getElementById('saveBtn'),
        deleteBtn:       document.getElementById('deleteBtn'),
    };

    // ---------- 2. Состояние ----------
    let currentObjectId = null;
    let currentObjectType = null;   // 'device' | 'component'
    let isEditMode = false;
    let currentRowsData = [];
    let currentTemplateId = null;
    let currentMeta = {};

    // ---------- 3. apiRequest — единая точка fetch ----------
    async function apiRequest(url, data) {
        document.body.style.cursor = 'wait';
        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': nodes.csrf.value,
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
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }
    // ---------- 4. resetInterface ----------
    function resetInterface() {
        currentObjectId = null;
        currentObjectType = null;
        currentTemplateId = null;
        isEditMode = false;
        currentRowsData = [];

        nodes.constructor.style.display = 'none';
        nodes.actions.style.visibility = 'hidden';
        nodes.welcome.style.display = 'block';
        nodes.title.firstChild.textContent = "Начало работы";
        nodes.tableHolder.innerHTML = '';
        nodes.baseFields.innerHTML = '';
        nodes.signatures.innerHTML = '';

        if (nodes.treePanel) {
            nodes.treePanel.querySelectorAll('.js-tree-target').forEach(i => i.classList.remove('active'));
        }
    }

    // ---------- 5. toggleEditMode ----------
    function toggleEditMode(disabled) {
        isEditMode = !disabled;

        nodes.editBtn.disabled = !disabled;
        nodes.saveBtn.disabled = disabled;

        // Перерисовка таблицы в режиме просмотра / редактирования
        renderTable();
        renderMeta(); 
    }
    function renderMeta() {
        nodes.baseFields.innerHTML = renderMetaFields(currentMeta);
    }
    
    function collectMetaFromInputs() {
        const result = { ...currentMeta };
        nodes.baseFields.querySelectorAll('.meta-input').forEach(inp => {
            const key = inp.getAttribute('data-key');
            result[key] = key === 'version' ? parseInt(inp.value, 10) : inp.value;
        });
        return result;
    }

// ---------- 6. renderTable ----------
function renderTable() {
    if (currentRowsData.length === 0 && !isEditMode) {
        nodes.tableHolder.innerHTML = '<p class="text-muted" style="padding:15px;">Операций пока нет.</p>';
        return;
    }

    // Всегда 5-й столбец — «Действия». В просмотре он пустой, но ширину держит.
    let html = `
        <table class="passport-table">
            <thead>
                <tr>
                    <th class="col-num">№</th>
                    <th class="col-operation">Наименование операции</th>
                    <th class="col-content">Содержание операции</th>
                    <th class="col-norm">Значение</th>
                    <th class="col-actions"></th>
                </tr>
            </thead>
            <tbody>
    `;

    currentRowsData.forEach((row, index) => {
        if (isEditMode) {
            html += `
                <tr class="editable-row" data-index="${index}">
                    <td class="col-num">${index + 1}</td>
                    <td class="col-operation"><input type="text" class="row-input operation-input" value="${escapeHtml(row.operation || '')}"></td>
                    <td class="col-content"><input type="text" class="row-input content-input" value="${escapeHtml(row.content || '')}"></td>
                    <td class="col-norm"><input type="text" class="row-input norm-input" value="${escapeHtml(row.norm || 'Соотв')}"></td>
                    <td class="col-actions">
                        <button type="button" class="add-row-btn" data-index="${index}" title="Вставить ниже">+</button>
                        <button type="button" class="delete-row-btn" data-index="${index}" title="Удалить">×</button>
                    </td>
                </tr>
            `;
        } else {
            html += `
                <tr>
                    <td class="col-num">${index + 1}</td>
                    <td class="col-operation">${escapeHtml(row.operation || '')}</td>
                    <td class="col-content">${escapeHtml(row.content || '—')}</td>
                    <td class="col-norm"><strong>${escapeHtml(row.norm || 'Соотв')}</strong></td>
                    <td class="col-actions"></td>
                </tr>
            `;
        }
    });

    html += `</tbody></table>`;

    nodes.tableHolder.innerHTML = html;

    if (isEditMode) initTableListeners();
}

    // ---------- 7. Слушатели таблицы ----------
function initTableListeners() {
    const table = nodes.tableHolder.querySelector('.passport-table');
    if (!table) return;

    // Изменение полей
    table.addEventListener('input', (e) => {
        const input = e.target.closest('.row-input');
        if (!input) return;

        const index = parseInt(input.closest('tr').getAttribute('data-index'), 10);
        if (input.classList.contains('operation-input')) currentRowsData[index].operation = input.value;
        if (input.classList.contains('content-input'))   currentRowsData[index].content   = input.value;
        if (input.classList.contains('norm-input'))      currentRowsData[index].norm      = input.value;
    });

    // Кнопки в строках
    table.addEventListener('click', (e) => {
        // Удалить
        const delBtn = e.target.closest('.delete-row-btn');
        if (delBtn) {
            const index = parseInt(delBtn.getAttribute('data-index'), 10);
            currentRowsData.splice(index, 1);
            renderTable();
            return;
        }

        // Вставить ниже
        const addBtn = e.target.closest('.add-row-btn');
        if (addBtn) {
            const index = parseInt(addBtn.getAttribute('data-index'), 10);
            currentRowsData.splice(index + 1, 0, {
                operation: '',
                content: '',
                norm: 'Соотв',
            });
            renderTable();
            return;
        }
    });
}
    // ---------- 8. selectTemplate — fetch + отрисовка ----------
    function selectTemplate(item) {
        if (!item) return;

        currentObjectType = item.getAttribute('data-type');
        currentObjectId   = item.getAttribute('data-id');

        if (!currentObjectId) return;

        nodes.welcome.style.display = 'none';
        nodes.constructor.style.display = 'block';
        nodes.actions.style.visibility = 'visible';
        nodes.tableHolder.innerHTML = '<p style="padding:15px;">Загрузка технологической карты...</p>';

        toggleEditMode(true);   // блокируем — пока не загружено

        const paramName = currentObjectType === 'device'
            ? 'device_template_id'
            : 'component_template_id';

        fetch(`template-rows/?${paramName}=${currentObjectId}`)
            .then(r => {
                if (!r.ok) throw new Error(`Ошибка сервера: ${r.status}`);
                return r.json();
            })
            .then(data => {
                if (!data.success) {
                    nodes.tableHolder.innerHTML = '<p style="color:red; padding:15px;">Ошибка загрузки данных.</p>';
                    return;
                }

                nodes.title.firstChild.textContent = data.title || 'Паспорт';
                currentTemplateId = data.template_id || null;
                currentMeta = data.meta || {};
                nodes.baseFields.innerHTML = renderMetaFields(data.meta);
                if (!data.has_template) {
                    nodes.tableHolder.innerHTML = `
                        <div style="padding:20px; text-align:center;">
                            <p>${data.message}</p>
                            <button class="btn" id="createTemplateBtn"
                                    style="padding:8px 20px; background:#3498db; border:none; color:#fff; border-radius:4px; cursor:pointer;">
                                Создать шаблон паспорта
                            </button>
                        </div>
                    `;
                    nodes.deleteBtn.disabled = true;

                    document.getElementById('createTemplateBtn').addEventListener('click', () => {
                        currentRowsData = [{ operation: 'Входной контроль', content: 'Проверка внешнего вида', norm: 'Соотв' }];
                        nodes.deleteBtn.disabled = false;
                        toggleEditMode(false);
                    });
                    return;
                }

                nodes.deleteBtn.disabled = false;
                currentRowsData = data.rows || [];
                renderTable();
                toggleEditMode(true);
            })
            .catch(err => {
                console.error(err);
                nodes.tableHolder.innerHTML = `<p style="color:red; padding:15px;">${err.message}</p>`;
            });
    }
    function renderMetaFields(meta) {
        if (!meta) return '';

        const ro = !isEditMode ? 'disabled' : '';
        const roAttr = isEditMode ? '' : 'disabled';

        return `
            <div class="meta-block">
                <div class="meta-row">
                    <label>Категория:</label>
                    <span>${escapeHtml(meta.category || '—')}</span>
                </div>
                <div class="meta-row">
                    <label>Наименование:</label>
                    <span>${escapeHtml(meta.name || '—')}</span>
                </div>
                <div class="meta-row">
                    <label>Децимальный номер:</label>
                    <span>${escapeHtml(meta.name_full || '—')}</span>
                </div>
                <div class="meta-row">
                    <label>Тип:</label>
                    <span>${escapeHtml(meta.device_type || '—')}</span>
                </div>

                <div class="meta-row">
                    <label>Заголовок паспорта:</label>
                    ${isEditMode
                        ? `<input type="text" class="meta-input" data-key="title" value="${escapeHtml(meta.title || '')}">`
                        : `<span>${escapeHtml(meta.title || '—')}</span>`
                    }
                </div>
                <div class="meta-row">
                    <label>Версия:</label>
                    ${isEditMode
                        ? `<input type="number" class="meta-input" data-key="version" value="${meta.version || 0}" min="1">`
                        : `<span>${meta.version || 0}</span>`
                    }
                </div>
                <div class="meta-row">
                    <label>Разработал:</label>
                    <span>${escapeHtml(meta.created_by || '—')}</span>
                    <small>${escapeHtml(meta.created_at || '')}</small>
                </div>
                <div class="meta-row">
                    <label>Внёс изменения:</label>
                    <span>${escapeHtml(meta.updated_by || '—')}</span>
                    <small>${escapeHtml(meta.updated_at || '')}</small>
                </div>
            </div>
        `;
    }
    // ---------- 9. Делегирование кликов в дереве ----------
    if (nodes.treePanel) {
        nodes.treePanel.addEventListener('click', (e) => {
            const item = e.target.closest('.js-tree-target');
            if (!item) return;

            if (isEditMode && !item.classList.contains('active')) {
                if (!confirm("Изменения не сохранены. Переключиться и потерять их?")) return;
            }

            nodes.treePanel.querySelectorAll('.js-tree-target').forEach(i => i.classList.remove('active'));
            item.classList.add('active');

            selectTemplate(item);
        });
    }

    // ---------- 10. Кнопки действий ----------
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

        const metaResult = await apiRequest('save-template-meta/', {
            object_id:   currentObjectId,
            object_type: currentObjectType,
            template_id: currentTemplateId,
            meta:        metaData,
        });

        if (!metaResult || !metaResult.success) {
            alert('Не удалось сохранить шапку паспорта.');
            return;
        }

        if (metaResult.template_id) currentTemplateId = metaResult.template_id;

        const rowsResult = await apiRequest('save-template-rows/', {
            object_id:   currentObjectId,
            object_type: currentObjectType,
            template_id: currentTemplateId,
            rows:        currentRowsData,
        });

        if (rowsResult && rowsResult.success) {
            currentMeta = { ...currentMeta, ...metaData };
            alert('Сохранено.');
            toggleEditMode(true);
        }
    });

    nodes.deleteBtn.addEventListener('click', async () => {
        if (!currentObjectId || !confirm('Удалить шаблон паспорта полностью?')) return;

        const result = await apiRequest('delete-template/', {
            object_id:   currentObjectId,
            object_type: currentObjectType,
        });

        if (result && result.success) {
            alert('Удалено.');
            resetInterface();
        }
    });

    // ---------- 11. Предупреждение при закрытии ----------
    window.addEventListener('beforeunload', (e) => {
        if (isEditMode) {
            e.preventDefault();
            e.returnValue = '';
        }
    });
});