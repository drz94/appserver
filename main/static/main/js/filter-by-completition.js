/**
 * Общий подсчёт статусов (window.filterByCompletition).
 * Ничего не знает о производстве: на входе — словарь или массив объектов,
 * на выходе — количество по всем встреченным статусам.
 * Приложение само решает, какие статусы считать «выполненными»,
 * и суммирует их через sumDone (в production: Сдан + Изготовлен).
 */
(function (global) {
    'use strict';

    /**
     * Подсчёт по полю статуса.
     * @param {Array|Object} items  массив объектов или словарь {id: obj}
     * @param {string} field        имя поля со статусом (по умолчанию "status")
     * @returns {{ total: number, byStatus: Object<string, number> }}
     */
    function count(items, field = 'status') {
        const list = Array.isArray(items) ? items : Object.values(items || {});
        const byStatus = {};
        for (const obj of list) {
            const s = obj && obj[field] != null ? String(obj[field]) : '';
            byStatus[s] = (byStatus[s] || 0) + 1;
        }
        return { total: list.length, byStatus };
    }

    /**
     * Сумма по выбранным статусам.
     * Принимает и результат count() ({total, byStatus}),
     * и готовый словарь вида {"completed": 2, ...} (например, посчитанный
     * на сервере — так дерево production получает счётчики без самих листьев).
     */
    function sumDone(counts, doneStatuses) {
        const byStatus = counts && counts.byStatus ? counts.byStatus : (counts || {});
        return (doneStatuses || []).reduce((acc, s) => acc + (byStatus[s] || 0), 0);
    }

    global.filterByCompletition = { count, sumDone };
})(window);
