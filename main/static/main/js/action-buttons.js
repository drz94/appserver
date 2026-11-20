/**
 * Универсальный контроллер панели действий (Редактировать / Сохранить / Удалить)
 * и сетевых запросов (window.actionButtons).
 * Работает в паре с шаблоном action-buttons-block.html и модулем create-modal.js.
 */
(function (global) {
    'use strict';

    /**
     * Инициализирует панель кнопок действий.
     *
     * @param {Object} opts
     *   - containerId: ID контейнера кнопок (по умолчанию 'dynamic-actions-container')
     *   - editBtnId / saveBtnId / deleteBtnId: ID кнопок
     *   - onEdit: колбэк при переключении режима редактирования (isEditMode) => void
     *   - onSave: асинхронный колбэк при нажатии «Сохранить» () => Promise<void>
     *   - onDelete: асинхронный колбэк при нажатии «Удалить» () => Promise<void>
     */
    function init({
        containerId = 'dynamic-actions-container',
        editBtnId   = 'editBtn',
        saveBtnId   = 'saveBtn',
        deleteBtnId = 'deleteBtn',
        onEdit      = () => {},
        onSave      = async () => {},
        onDelete    = async () => {},
    } = {}) {
        const container = document.getElementById(containerId);
        const editBtn   = document.getElementById(editBtnId);
        const saveBtn   = document.getElementById(saveBtnId);
        const deleteBtn = document.getElementById(deleteBtnId);

        let hasSelection = false;
        let isEditMode   = false;

        function updateUI() {
            if (container) {
                container.style.visibility = hasSelection ? 'visible' : 'hidden';
            }
            if (editBtn)   editBtn.disabled   = !hasSelection || isEditMode;
            if (saveBtn)   saveBtn.disabled   = !hasSelection || !isEditMode;
            if (deleteBtn) deleteBtn.disabled = !hasSelection || isEditMode;
        }

        function setSelection(selected) {
            hasSelection = !!selected;
            if (!hasSelection) isEditMode = false;
            updateUI();
        }

        function setEditMode(edit, silent = false) {
            isEditMode = !!edit;
            updateUI();
            if (!silent) onEdit(isEditMode);
        }

        if (editBtn) {
            editBtn.addEventListener('click', () => {
                if (!hasSelection) return;
                setEditMode(true);
            });
        }

        if (saveBtn) {
            saveBtn.addEventListener('click', async () => {
                if (!hasSelection || !isEditMode) return;
                await onSave();
            });
        }

        if (deleteBtn) {
            deleteBtn.addEventListener('click', async () => {
                if (!hasSelection || isEditMode) return;
                await onDelete();
            });
        }

        // Автоматическая защита от закрытия вкладки при несохранённых данных
        window.addEventListener('beforeunload', (e) => {
            if (isEditMode) {
                e.preventDefault();
                e.returnValue = '';
            }
        });

        updateUI();

        return {
            get isEditMode() { return isEditMode; },
            setSelection,
            setEditMode,
        };
    }

    global.actionButtons = {
        init,
    };
})(window);