/**
 * AUTO-GENERATED из schemas/openapi.json — не править руками.
 * Перегенерировать: python scripts/gen_api.py (в корне репозитория).
 * Короткие имена для кода — в types/contract.ts.
 */

export interface paths {
    "/api/v2/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Login */
        post: operations["login_api_v2_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Logout */
        post: operations["logout_api_v2_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/auth/sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Sessions */
        get: operations["sessions_api_v2_auth_sessions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/auth/sessions/{session_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Revoke Session */
        delete: operations["revoke_session_api_v2_auth_sessions__session_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/auth/sessions/revoke-others": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Revoke Others */
        post: operations["revoke_others_api_v2_auth_sessions_revoke_others_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/auth/password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Change Password */
        post: operations["change_password_api_v2_auth_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/auth/reset": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reset Password */
        post: operations["reset_password_api_v2_auth_reset_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Me */
        get: operations["get_me_api_v2_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/me/onboarding-done": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark Onboarding Done */
        post: operations["mark_onboarding_done_api_v2_me_onboarding_done_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/dashboard": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Dashboard */
        get: operations["get_dashboard_api_v2_dashboard_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Tasks */
        get: operations["list_tasks_api_v2_tasks_get"];
        put?: never;
        /** Create Task */
        post: operations["create_task_api_v2_tasks_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/work-categories": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Work Categories */
        get: operations["list_work_categories_api_v2_work_categories_get"];
        put?: never;
        /** Create Work Category */
        post: operations["create_work_category_api_v2_work_categories_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/work-categories/{category_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Work Category */
        patch: operations["update_work_category_api_v2_work_categories__category_id__patch"];
        trace?: never;
    };
    "/api/v2/work-categories/{category_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive Work Category */
        post: operations["archive_work_category_api_v2_work_categories__category_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/work-categories/{category_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Work Category */
        post: operations["restore_work_category_api_v2_work_categories__category_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/reorder": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reorder Tasks
         * @description Persist manual_order for a list of task IDs (0-based index).
         *
         *     Only tasks belonging to the authenticated user are accepted.
         *     Tasks not in the list are left untouched.
         */
        post: operations["reorder_tasks_api_v2_tasks_reorder_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/{task_id}/complete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Complete Task */
        post: operations["complete_task_api_v2_tasks__task_id__complete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/{task_id}/uncomplete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Uncomplete Task
         * @description Снять выполнение задачи (undo). Возвращает её в ACTIVE.
         */
        post: operations["uncomplete_task_api_v2_tasks__task_id__uncomplete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/{task_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive Task */
        post: operations["archive_task_api_v2_tasks__task_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/{task_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Task */
        get: operations["get_task_api_v2_tasks__task_id__get"];
        put?: never;
        post?: never;
        /** Delete Task */
        delete: operations["delete_task_api_v2_tasks__task_id__delete"];
        options?: never;
        head?: never;
        /** Update Task */
        patch: operations["update_task_api_v2_tasks__task_id__patch"];
        trace?: never;
    };
    "/api/v2/tasks/{task_id}/reminders": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Task Reminders */
        get: operations["list_task_reminders_api_v2_tasks__task_id__reminders_get"];
        put?: never;
        /** Add Task Reminder */
        post: operations["add_task_reminder_api_v2_tasks__task_id__reminders_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/{task_id}/reminders/{reminder_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Task Reminder */
        delete: operations["delete_task_reminder_api_v2_tasks__task_id__reminders__reminder_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/{task_id}/duplicate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Duplicate Task */
        post: operations["duplicate_task_api_v2_tasks__task_id__duplicate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/task-presets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Task Presets */
        get: operations["list_task_presets_api_v2_task_presets_get"];
        put?: never;
        /** Create Task Preset */
        post: operations["create_task_preset_api_v2_task_presets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/task-presets/{preset_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Task Preset */
        patch: operations["update_task_preset_api_v2_task_presets__preset_id__patch"];
        trace?: never;
    };
    "/api/v2/task-presets/{preset_id}/move": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Move Task Preset */
        post: operations["move_task_preset_api_v2_task_presets__preset_id__move_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/reminder-presets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Reminder Presets */
        get: operations["list_reminder_presets_api_v2_reminder_presets_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/task-templates": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Task Templates */
        get: operations["list_task_templates_api_v2_task_templates_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/task-templates/{template_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Archive Task Template */
        delete: operations["archive_task_template_api_v2_task_templates__template_id__delete"];
        options?: never;
        head?: never;
        /** Update Task Template */
        patch: operations["update_task_template_api_v2_task_templates__template_id__patch"];
        trace?: never;
    };
    "/api/v2/task-templates/{template_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Task Template */
        post: operations["restore_task_template_api_v2_task_templates__template_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/task-occurrences/{occurrence_id}/skip": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Skip Task Occurrence */
        post: operations["skip_task_occurrence_api_v2_task_occurrences__occurrence_id__skip_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/task-occurrences/{occurrence_id}/reschedule": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reschedule Task Occurrence */
        post: operations["reschedule_task_occurrence_api_v2_task_occurrences__occurrence_id__reschedule_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/{task_id}/attachments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Attachments */
        get: operations["list_attachments_api_v2_tasks__task_id__attachments_get"];
        put?: never;
        /** Upload Attachment */
        post: operations["upload_attachment_api_v2_tasks__task_id__attachments_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/{task_id}/attachments/{attachment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Attachment */
        delete: operations["delete_attachment_api_v2_tasks__task_id__attachments__attachment_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/tasks/{task_id}/attachments/{attachment_id}/download": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Download Attachment */
        get: operations["download_attachment_api_v2_tasks__task_id__attachments__attachment_id__download_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/notifications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Notifications */
        get: operations["list_notifications_api_v2_notifications_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/notifications/badge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Notifications Badge */
        get: operations["notifications_badge_api_v2_notifications_badge_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/notifications/{notification_id}/read": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark Read */
        post: operations["mark_read_api_v2_notifications__notification_id__read_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/notifications/mark-all-read": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark All Read */
        post: operations["mark_all_read_api_v2_notifications_mark_all_read_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/notification-settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Settings */
        get: operations["get_settings_api_v2_notification_settings_get"];
        put?: never;
        /** Save Settings */
        post: operations["save_settings_api_v2_notification_settings_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/notification-settings/kinds": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Save Kinds */
        post: operations["save_kinds_api_v2_notification_settings_kinds_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/notification-settings/telegram": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Telegram Save */
        post: operations["telegram_save_api_v2_notification_settings_telegram_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/notification-settings/telegram/disconnect": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Telegram Disconnect */
        post: operations["telegram_disconnect_api_v2_notification_settings_telegram_disconnect_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/notification-settings/telegram/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Telegram Test */
        post: operations["telegram_test_api_v2_notification_settings_telegram_test_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/telegram/webhook/{secret}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Telegram Webhook */
        post: operations["telegram_webhook_api_v2_telegram_webhook__secret__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/debts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Debts */
        get: operations["list_debts_api_v2_debts_get"];
        put?: never;
        /** Create Debt */
        post: operations["create_debt_api_v2_debts_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/debts/{debt_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Debt */
        delete: operations["delete_debt_api_v2_debts__debt_id__delete"];
        options?: never;
        head?: never;
        /** Update Debt */
        patch: operations["update_debt_api_v2_debts__debt_id__patch"];
        trace?: never;
    };
    "/api/v2/debts/{debt_id}/payments/{payment_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Delete Payment
         * @description Снять платёж, заведённый руками.
         *
         *     Руками их больше не заводят — возврат проводят операцией. Ручка
         *     осталась для старых записей: завести такой платёж нельзя, а вот
         *     ошибиться им когда-то было можно, и убрать его должно быть чем.
         */
        delete: operations["delete_payment_api_v2_debts__debt_id__payments__payment_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/debts/{debt_id}/close": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Close Debt
         * @description Закрыть долг руками — то есть простить остаток.
         *
         *     Возвраты денег сюда не ходят: их проводят операцией, и когда сумма
         *     операций покрывает долг, он закрывается сам (см. finance.
         *     _register_debt_payment). Значит ручное закрытие означает ровно одно:
         *     остаток прощён — мной или мне. Отдельного поля для этого не нужно,
         *     разница видна по платежам: закрыт с недоплатой — прощён.
         */
        post: operations["close_debt_api_v2_debts__debt_id__close_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/debts/{debt_id}/reopen": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reopen Debt */
        post: operations["reopen_debt_api_v2_debts__debt_id__reopen_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/capital-goal": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Capital Goal */
        get: operations["get_capital_goal_api_v2_capital_goal_get"];
        /** Set Capital Goal */
        put: operations["set_capital_goal_api_v2_capital_goal_put"];
        post?: never;
        /** Delete Capital Goal */
        delete: operations["delete_capital_goal_api_v2_capital_goal_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/capital-goal/history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Capital History
         * @description Капитал на конец дня ровным шагом до сегодня. Запросов к базе столько
         *     же, сколько за 3 месяца: история считается одним проходом по ленте.
         *
         *     Считаем каждый день, а отдаём каждый step-й — плюс день максимума и
         *     день минимума: их суммы подписаны на графике, и шаг не должен прятать
         *     настоящий пик (иначе максимум за 3 года выходил меньше, чем за 3 месяца).
         */
        get: operations["get_capital_history_api_v2_capital_goal_history_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/year-goals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Year Goals */
        get: operations["get_year_goals_api_v2_year_goals_get"];
        put?: never;
        /** Create Year Goal */
        post: operations["create_year_goal_api_v2_year_goals_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/year-goals/carry-over": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Carry Over Year Goals */
        post: operations["carry_over_year_goals_api_v2_year_goals_carry_over_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/year-goals/task-goals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Task Goal Options */
        get: operations["get_task_goal_options_api_v2_year_goals_task_goals_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/year-goals/event-options": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Event Goal Options */
        get: operations["get_event_goal_options_api_v2_year_goals_event_options_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/year-goals/{goal_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Year Goal */
        get: operations["get_year_goal_api_v2_year_goals__goal_id__get"];
        put?: never;
        post?: never;
        /** Delete Year Goal */
        delete: operations["delete_year_goal_api_v2_year_goals__goal_id__delete"];
        options?: never;
        head?: never;
        /** Update Year Goal */
        patch: operations["update_year_goal_api_v2_year_goals__goal_id__patch"];
        trace?: never;
    };
    "/api/v2/plan-accuracy/verdict": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Verdict
         * @description Текущий вердикт ячейки + классификация (для окна плана в бюджете).
         */
        get: operations["get_verdict_api_v2_plan_accuracy_verdict_get"];
        put?: never;
        /** Set Verdict */
        post: operations["set_verdict_api_v2_plan_accuracy_verdict_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/habits": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Habits */
        get: operations["get_habits_api_v2_habits_get"];
        put?: never;
        /** Create Habit */
        post: operations["create_habit_api_v2_habits_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/habits/{habit_id}/complete-today": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Complete Habit Today */
        post: operations["complete_habit_today_api_v2_habits__habit_id__complete_today_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/habits/{habit_id}/skip-today": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Skip Habit Today */
        post: operations["skip_habit_today_api_v2_habits__habit_id__skip_today_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/habits/{habit_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Archive Habit */
        delete: operations["archive_habit_api_v2_habits__habit_id__delete"];
        options?: never;
        head?: never;
        /** Update Habit */
        patch: operations["update_habit_api_v2_habits__habit_id__patch"];
        trace?: never;
    };
    "/api/v2/habits/{habit_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Habit */
        post: operations["restore_habit_api_v2_habits__habit_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/habits/{habit_id}/increment-today": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Increment Habit Today */
        post: operations["increment_habit_today_api_v2_habits__habit_id__increment_today_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/habits/{habit_id}/decrement-today": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Decrement Habit Today */
        post: operations["decrement_habit_today_api_v2_habits__habit_id__decrement_today_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/habits/occurrences/{occurrence_id}/complete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Complete Habit Occurrence */
        post: operations["complete_habit_occurrence_api_v2_habits_occurrences__occurrence_id__complete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/task-occurrences/{occurrence_id}/complete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Complete Task Occurrence */
        post: operations["complete_task_occurrence_api_v2_task_occurrences__occurrence_id__complete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/task-occurrences/{occurrence_id}/uncomplete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Uncomplete Task Occurrence
         * @description Снять выполнение вхождения повторяющейся задачи (undo).
         */
        post: operations["uncomplete_task_occurrence_api_v2_task_occurrences__occurrence_id__uncomplete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/subscriptions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Subscriptions */
        get: operations["get_subscriptions_api_v2_subscriptions_get"];
        put?: never;
        /** Create Subscription */
        post: operations["create_subscription_api_v2_subscriptions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/subscriptions/{sub_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Archive Subscription */
        delete: operations["archive_subscription_api_v2_subscriptions__sub_id__delete"];
        options?: never;
        head?: never;
        /** Update Subscription */
        patch: operations["update_subscription_api_v2_subscriptions__sub_id__patch"];
        trace?: never;
    };
    "/api/v2/subscriptions/{sub_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Subscription */
        post: operations["restore_subscription_api_v2_subscriptions__sub_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/subscriptions/{sub_id}/members/{member_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Archive Member */
        delete: operations["archive_member_api_v2_subscriptions__sub_id__members__member_id__delete"];
        options?: never;
        head?: never;
        /** Update Member */
        patch: operations["update_member_api_v2_subscriptions__sub_id__members__member_id__patch"];
        trace?: never;
    };
    "/api/v2/subscriptions/{sub_id}/renew": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Renew Subscription */
        post: operations["renew_subscription_api_v2_subscriptions__sub_id__renew_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/subscriptions/{sub_id}/compensate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Compensate Subscription */
        post: operations["compensate_subscription_api_v2_subscriptions__sub_id__compensate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/subscriptions/{sub_id}/members": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add Member */
        post: operations["add_member_api_v2_subscriptions__sub_id__members_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/contacts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Contacts */
        get: operations["list_contacts_api_v2_contacts_get"];
        put?: never;
        /** Create Contact */
        post: operations["create_contact_api_v2_contacts_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/contacts/{contact_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Contact */
        delete: operations["delete_contact_api_v2_contacts__contact_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Events */
        get: operations["get_events_api_v2_events_get"];
        put?: never;
        /** Create Event */
        post: operations["create_event_api_v2_events_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/occurrences/{occurrence_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Occurrence */
        delete: operations["delete_occurrence_api_v2_events_occurrences__occurrence_id__delete"];
        options?: never;
        head?: never;
        /** Update Occurrence */
        patch: operations["update_occurrence_api_v2_events_occurrences__occurrence_id__patch"];
        trace?: never;
    };
    "/api/v2/events/occurrences/{occurrence_id}/duplicate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Duplicate Occurrence */
        post: operations["duplicate_occurrence_api_v2_events_occurrences__occurrence_id__duplicate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/occurrences/{occurrence_id}/reschedule": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reschedule Occurrence */
        post: operations["reschedule_occurrence_api_v2_events_occurrences__occurrence_id__reschedule_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/event-templates": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Event Templates */
        get: operations["list_event_templates_api_v2_event_templates_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/{event_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Event */
        get: operations["get_event_api_v2_events__event_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Event */
        patch: operations["update_event_api_v2_events__event_id__patch"];
        trace?: never;
    };
    "/api/v2/events/{event_id}/recurrence": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Event Recurrence
         * @description Текущее повторение в терминах формы — чтобы она открывалась заполненной.
         */
        get: operations["get_event_recurrence_api_v2_events__event_id__recurrence_get"];
        /**
         * Set Event Recurrence
         * @description Задать или изменить повторение события.
         *
         *     Существующие вхождения сохраняются избирательно: удаляются только
         *     будущие, порождённые правилом и не отменённые. Прошлое остаётся
         *     историей, перенесённые вручную переживают смену правила, отменённые
         *     не воскресают. Эта семантика уже была в rebuild_event_occurrences —
         *     здесь она просто становится доступна новому интерфейсу.
         */
        put: operations["set_event_recurrence_api_v2_events__event_id__recurrence_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/occurrences/{occurrence_id}/complete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Complete Occurrence
         * @description Manually mark an event occurrence as completed.
         */
        post: operations["complete_occurrence_api_v2_events_occurrences__occurrence_id__complete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/occurrences/{occurrence_id}/uncomplete": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Uncomplete Occurrence
         * @description Mark a completed occurrence as not completed.
         */
        post: operations["uncomplete_occurrence_api_v2_events_occurrences__occurrence_id__uncomplete_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/{event_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive Event */
        post: operations["archive_event_api_v2_events__event_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/{event_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Event */
        post: operations["restore_event_api_v2_events__event_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/{event_id}/reminders": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Event Reminders */
        get: operations["list_event_reminders_api_v2_events__event_id__reminders_get"];
        put?: never;
        /** Add Event Reminder */
        post: operations["add_event_reminder_api_v2_events__event_id__reminders_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/{event_id}/reminders/{reminder_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Event Reminder */
        delete: operations["delete_event_reminder_api_v2_events__event_id__reminders__reminder_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/events/rebuild-projector": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Rebuild Projector
         * @description Re-run the events projector to fix missing occurrences.
         */
        post: operations["rebuild_projector_api_v2_events_rebuild_projector_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/wallets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Wallets */
        get: operations["list_wallets_api_v2_wallets_get"];
        put?: never;
        /** Create Wallet */
        post: operations["create_wallet_api_v2_wallets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/wallets/{wallet_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Archive Wallet */
        delete: operations["archive_wallet_api_v2_wallets__wallet_id__delete"];
        options?: never;
        head?: never;
        /** Rename Wallet */
        patch: operations["rename_wallet_api_v2_wallets__wallet_id__patch"];
        trace?: never;
    };
    "/api/v2/wallets/{wallet_id}/actualize-balance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Actualize Balance */
        post: operations["actualize_balance_api_v2_wallets__wallet_id__actualize_balance_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/wallets/{wallet_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Wallet */
        post: operations["restore_wallet_api_v2_wallets__wallet_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/fin-categories/suggest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Suggest Fin Categories
         * @description Статьи по убыванию уместности — для подстановки наверх списка.
         *
         *     Отличие от флага is_frequent (он считает голое количество за 30 дней):
         *     здесь свежие операции весят больше старых, а главное — учитывается сумма.
         *     300 рублей и 120 тысяч почти наверняка разные статьи, даже если обе
         *     популярны.
         */
        get: operations["suggest_fin_categories_api_v2_fin_categories_suggest_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/fin-categories": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Fin Categories */
        get: operations["list_fin_categories_api_v2_fin_categories_get"];
        put?: never;
        /** Create Fin Category */
        post: operations["create_fin_category_api_v2_fin_categories_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/fin-categories/{category_id}/mandatory": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set Category Mandatory
         * @description Mark/unmark an expense category as mandatory (обязательный расход).
         */
        post: operations["set_category_mandatory_api_v2_fin_categories__category_id__mandatory_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/fin-categories/{category_id}/regular": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set Category Regular
         * @description Отметить статью расходов регулярным платежом или снять отметку.
         */
        post: operations["set_category_regular_api_v2_fin_categories__category_id__regular_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/fin-categories/{category_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Fin Category */
        patch: operations["update_fin_category_api_v2_fin_categories__category_id__patch"];
        trace?: never;
    };
    "/api/v2/fin-categories/{category_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive Fin Category */
        post: operations["archive_fin_category_api_v2_fin_categories__category_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/fin-categories/{category_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Fin Category */
        post: operations["restore_fin_category_api_v2_fin_categories__category_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/transactions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Transactions */
        get: operations["list_transactions_api_v2_transactions_get"];
        put?: never;
        /** Create Transaction */
        post: operations["create_transaction_api_v2_transactions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/transactions/aggregate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Aggregate Transactions */
        post: operations["aggregate_transactions_api_v2_transactions_aggregate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/transactions/suggest-category": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Suggest Category */
        post: operations["suggest_category_api_v2_transactions_suggest_category_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/transactions/{transaction_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Cancel Transaction */
        delete: operations["cancel_transaction_api_v2_transactions__transaction_id__delete"];
        options?: never;
        head?: never;
        /** Update Transaction */
        patch: operations["update_transaction_api_v2_transactions__transaction_id__patch"];
        trace?: never;
    };
    "/api/v2/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Plan */
        get: operations["get_plan_api_v2_plan_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/profile/ui-prefs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Ui Prefs */
        get: operations["get_ui_prefs_api_v2_profile_ui_prefs_get"];
        /** Put Ui Prefs */
        put: operations["put_ui_prefs_api_v2_profile_ui_prefs_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/profile": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Profile */
        get: operations["get_profile_api_v2_profile_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Budget Summary */
        get: operations["budget_summary_api_v2_budget_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/matrix": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Budget Matrix */
        get: operations["budget_matrix_api_v2_budget_matrix_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Save Budget Plan */
        post: operations["save_budget_plan_api_v2_budget_plan_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/plan-split": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Save Budget Plan Split
         * @description Бюджет по половинам: разбить план статьи на 1-ю и 2-ю части месяца.
         */
        post: operations["save_budget_plan_split_api_v2_budget_plan_split_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/categories/reorder": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reorder Categories */
        post: operations["reorder_categories_api_v2_categories_reorder_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/goal-plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Save Goal Plan */
        post: operations["save_goal_plan_api_v2_budget_goal_plan_post"];
        /**
         * Clear Goal Plan
         * @description Убрать вписанную руками сумму и вернуть клетку к расчётной.
         *
         *     Нужно именно удаление, а не запись нуля: ноль — это осознанное «в
         *     этом месяце не откладываю», он так же перебивает накопительный план.
         *     Без этой ручки ноль было бы невозможно отменить.
         */
        delete: operations["clear_goal_plan_api_v2_budget_goal_plan_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/toggle-visibility": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Toggle Category Visibility */
        post: operations["toggle_category_visibility_api_v2_budget_toggle_visibility_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/toggle-goal-visibility": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Toggle Goal Visibility */
        post: operations["toggle_goal_visibility_api_v2_budget_toggle_goal_visibility_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/closures": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Closures
         * @description Все закрытые (статья/цель × месяц) для аккаунта. Их немного.
         */
        get: operations["list_closures_api_v2_budget_closures_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/closures/toggle": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Toggle Closure */
        post: operations["toggle_closure_api_v2_budget_closures_toggle_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/other-breakdown": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Other Breakdown
         * @description Из чего складывается строка «Прочие» за месяц.
         *
         *     Туда сливается всё, чему не досталось строки в таблице: скрытые
         *     статьи и архивные. Сумма была видна, а что внутри — нет, и редкий
         *     расход вроде годового интернета оставался безымянным.
         */
        get: operations["other_breakdown_api_v2_budget_other_breakdown_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/planned-ops": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Budget Planned Ops
         * @description Из каких плановых операций сложился план клетки бюджета.
         *
         *     Те же условия, что у плана в матрице: шаблон не в архиве, платёж не
         *     пропущен, месяц — по дате с учётом переноса. У строки-группы — и
         *     платежи её подстатей. Каждый платёж открывается тем же окном, что из
         *     календаря: своя сумма, «этот и следующие», перенос.
         */
        get: operations["budget_planned_ops_api_v2_budget_planned_ops_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/budget/plan-suggestion": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Plan Suggestion
         * @description Типичный факт по статье за 6 закрытых месяцев.
         *
         *     Не среднее (его перекашивает разовый скачок), а средневзвешенное по
         *     похожести: каждый месяц весит числом близких (±15%) месяцев — та сумма,
         *     что повторяется чаще, и получается.
         */
        get: operations["plan_suggestion_api_v2_budget_plan_suggestion_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/goals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Goals */
        get: operations["list_goals_api_v2_goals_get"];
        put?: never;
        /** Create Goal */
        post: operations["create_goal_api_v2_goals_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/goals/reorder": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Reorder Goals
         * @description Update sort_order for multiple goals at once.
         */
        patch: operations["reorder_goals_api_v2_goals_reorder_patch"];
        trace?: never;
    };
    "/api/v2/goals/{goal_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Goal */
        patch: operations["update_goal_api_v2_goals__goal_id__patch"];
        trace?: never;
    };
    "/api/v2/goals/{goal_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive Goal */
        post: operations["archive_goal_api_v2_goals__goal_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/goals/{goal_id}/unarchive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Unarchive Goal */
        post: operations["unarchive_goal_api_v2_goals__goal_id__unarchive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/goals/rebuild-allocations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Rebuild Goal Allocations
         * @description Пересобрать распределение денег по целям с нуля (реплей событий).
         *
         *     Ремонт для «зависших» денег: исторические доходы на SAVINGS-кошельки,
         *     созданные до появления to_goal_id у INCOME, при реплее падают в системную
         *     цель «Без цели» (фолбэк в проекторе). Идемпотентно.
         */
        post: operations["rebuild_goal_allocations_api_v2_goals_rebuild_allocations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/goals/saving-plans/breakdown": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Goal Month Breakdown
         * @description Разбивка клетки «Отложить»: ручная сумма и вклад каждого плана.
         *
         *     В бюджете у цели одна строка, и несколько планов складываются в одно
         *     число. По нему не видно, сколько тут «на др брата», а сколько на
         *     чей-то ещё, — за этим и нужна разбивка.
         */
        get: operations["goal_month_breakdown_api_v2_goals_saving_plans_breakdown_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/goals/saving-plans": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Saving Plans */
        get: operations["list_saving_plans_api_v2_goals_saving_plans_get"];
        put?: never;
        /** Create Saving Plan */
        post: operations["create_saving_plan_api_v2_goals_saving_plans_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/goals/saving-plans/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Preview Saving Plan
         * @description Расчёт до сохранения: по сколько в месяц и сколько месяцев.
         */
        post: operations["preview_saving_plan_api_v2_goals_saving_plans_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/goals/saving-plans/{plan_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Saving Plan */
        delete: operations["delete_saving_plan_api_v2_goals_saving_plans__plan_id__delete"];
        options?: never;
        head?: never;
        /** Update Saving Plan */
        patch: operations["update_saving_plan_api_v2_goals_saving_plans__plan_id__patch"];
        trace?: never;
    };
    "/api/v2/goals/saving-plans/{plan_id}/continue": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Continue Saving Plan
         * @description Завести следующий цикл вместо завершённого плана.
         *
         *     Для покупок, которые повторяются, но дорожают: зимняя куртка в этом
         *     году 10 000, в следующем 12 000 — и настоящая сумма известна только
         *     после покупки. Поэтому «каждый год» тут не подходит: он повторяет
         *     цикл с прежней суммой молча.
         *
         *     Старый план выключается, а не удаляется: он остаётся историей, по
         *     которой видно, сколько эта покупка стоила раньше.
         */
        post: operations["continue_saving_plan_api_v2_goals_saving_plans__plan_id__continue_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/planned-ops": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Planned Ops */
        get: operations["list_planned_ops_api_v2_planned_ops_get"];
        put?: never;
        /** Create Planned Op */
        post: operations["create_planned_op_api_v2_planned_ops_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/planned-ops/upcoming": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Upcoming */
        get: operations["list_upcoming_api_v2_planned_ops_upcoming_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/planned-ops/occurrences/{occurrence_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Planned Op Occurrence */
        patch: operations["update_planned_op_occurrence_api_v2_planned_ops_occurrences__occurrence_id__patch"];
        trace?: never;
    };
    "/api/v2/planned-ops/occurrences/{occurrence_id}/skip": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Skip Occurrence */
        post: operations["skip_occurrence_api_v2_planned_ops_occurrences__occurrence_id__skip_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/planned-ops/occurrences/{occurrence_id}/done": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark Occurrence Done */
        post: operations["mark_occurrence_done_api_v2_planned_ops_occurrences__occurrence_id__done_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/planned-ops/{template_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Planned Op */
        patch: operations["update_planned_op_api_v2_planned_ops__template_id__patch"];
        trace?: never;
    };
    "/api/v2/planned-ops/{template_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive Planned Op */
        post: operations["archive_planned_op_api_v2_planned_ops__template_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/planned-ops/{template_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Planned Op */
        post: operations["restore_planned_op_api_v2_planned_ops__template_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/analytics/productivity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Analytics Productivity */
        get: operations["analytics_productivity_api_v2_analytics_productivity_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/analytics/budget-stats": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Budget Stats */
        get: operations["budget_stats_api_v2_analytics_budget_stats_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/analytics/savings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Savings Report
         * @description Отчёт по накопительным кошелькам.
         *
         *     Семантика: TRANSFER на кошелёк — взнос своих денег, INCOME — доход
         *     (проценты). Доходность = доход за окно / средний баланс (по остаткам
         *     на конец месяца), в годовых.
         */
        get: operations["savings_report_api_v2_analytics_savings_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/push/vapid-key": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Vapid Key */
        get: operations["vapid_key_api_v2_push_vapid_key_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/push/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Push Status */
        get: operations["push_status_api_v2_push_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/push/subscribe": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Subscribe */
        post: operations["subscribe_api_v2_push_subscribe_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/push/unsubscribe": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Unsubscribe */
        post: operations["unsubscribe_api_v2_push_unsubscribe_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/push/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Test Push */
        post: operations["test_push_api_v2_push_test_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/lists": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Lists */
        get: operations["get_lists_api_v2_lists_get"];
        put?: never;
        /** Create List */
        post: operations["create_list_api_v2_lists_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/lists/{list_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get List */
        get: operations["get_list_api_v2_lists__list_id__get"];
        put?: never;
        post?: never;
        /** Delete List */
        delete: operations["delete_list_api_v2_lists__list_id__delete"];
        options?: never;
        head?: never;
        /** Update List */
        patch: operations["update_list_api_v2_lists__list_id__patch"];
        trace?: never;
    };
    "/api/v2/lists/{list_id}/groups": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Group */
        post: operations["create_group_api_v2_lists__list_id__groups_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/lists/groups/{group_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Group */
        delete: operations["delete_group_api_v2_lists_groups__group_id__delete"];
        options?: never;
        head?: never;
        /** Update Group */
        patch: operations["update_group_api_v2_lists_groups__group_id__patch"];
        trace?: never;
    };
    "/api/v2/lists/{list_id}/groups/reorder": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reorder Groups */
        post: operations["reorder_groups_api_v2_lists__list_id__groups_reorder_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/lists/{list_id}/items": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Item */
        post: operations["create_item_api_v2_lists__list_id__items_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/lists/items/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Item */
        delete: operations["delete_item_api_v2_lists_items__item_id__delete"];
        options?: never;
        head?: never;
        /** Update Item */
        patch: operations["update_item_api_v2_lists_items__item_id__patch"];
        trace?: never;
    };
    "/api/v2/lists/{list_id}/items/reorder": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reorder Items */
        post: operations["reorder_items_api_v2_lists__list_id__items_reorder_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/lists/{list_id}/plan-items": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Plan Items */
        get: operations["get_plan_items_api_v2_lists__list_id__plan_items_get"];
        put?: never;
        /** Create Plan Item */
        post: operations["create_plan_item_api_v2_lists__list_id__plan_items_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/lists/{list_id}/plan-items/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Plan Item */
        delete: operations["delete_plan_item_api_v2_lists__list_id__plan_items__item_id__delete"];
        options?: never;
        head?: never;
        /** Update Plan Item */
        patch: operations["update_plan_item_api_v2_lists__list_id__plan_items__item_id__patch"];
        trace?: never;
    };
    "/api/v2/lists/{list_id}/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get List Summary */
        get: operations["get_list_summary_api_v2_lists__list_id__summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/share/{slug}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Shared List */
        get: operations["get_shared_list_api_v2_share__slug__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/share/{slug}/items/{item_id}/reserve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reserve Item */
        post: operations["reserve_item_api_v2_share__slug__items__item_id__reserve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/lists/items/{item_id}/image": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Serve Image
         * @description Serve image — public if list is public, otherwise requires auth.
         */
        get: operations["serve_image_api_v2_lists_items__item_id__image_get"];
        put?: never;
        /** Upload Image */
        post: operations["upload_image_api_v2_lists_items__item_id__image_post"];
        /** Delete Image */
        delete: operations["delete_image_api_v2_lists_items__item_id__image_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/admin/openai-config": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Openai Config */
        get: operations["get_openai_config_api_v2_admin_openai_config_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Openai Config */
        patch: operations["update_openai_config_api_v2_admin_openai_config_patch"];
        trace?: never;
    };
    "/api/v2/admin/openai-config/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Test Openai Connection */
        post: operations["test_openai_connection_api_v2_admin_openai_config_test_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/admin/kinopoisk-config": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Kinopoisk Config */
        get: operations["get_kinopoisk_config_api_v2_admin_kinopoisk_config_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Kinopoisk Config */
        patch: operations["update_kinopoisk_config_api_v2_admin_kinopoisk_config_patch"];
        trace?: never;
    };
    "/api/v2/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Search Endpoint */
        get: operations["search_endpoint_api_v2_search_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/counters": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Counters */
        get: operations["list_counters_api_v2_counters_get"];
        put?: never;
        /** Create Counter */
        post: operations["create_counter_api_v2_counters_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/counters/{counter_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Counter */
        delete: operations["delete_counter_api_v2_counters__counter_id__delete"];
        options?: never;
        head?: never;
        /** Update Counter */
        patch: operations["update_counter_api_v2_counters__counter_id__patch"];
        trace?: never;
    };
    "/api/v2/counters/{counter_id}/increment": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Increment Counter */
        post: operations["increment_counter_api_v2_counters__counter_id__increment_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/counters/{counter_id}/decrement": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Decrement Counter */
        post: operations["decrement_counter_api_v2_counters__counter_id__decrement_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/caldav-token": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Or Create Token
         * @description Return the existing CalDAV token, or generate one on first call.
         */
        get: operations["get_or_create_token_api_v2_caldav_token_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/caldav-token/regenerate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Regenerate Token
         * @description Invalidate the current token and issue a new one.
         */
        post: operations["regenerate_token_api_v2_caldav_token_regenerate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/documents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Documents */
        get: operations["list_documents_api_v2_documents_get"];
        put?: never;
        /** Create Document */
        post: operations["create_document_api_v2_documents_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/documents/{doc_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Archive Document */
        delete: operations["archive_document_api_v2_documents__doc_id__delete"];
        options?: never;
        head?: never;
        /** Update Document */
        patch: operations["update_document_api_v2_documents__doc_id__patch"];
        trace?: never;
    };
    "/api/v2/documents/{doc_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Document */
        post: operations["restore_document_api_v2_documents__doc_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/maintenance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Maintenance */
        get: operations["list_maintenance_api_v2_maintenance_get"];
        put?: never;
        /** Create Maintenance */
        post: operations["create_maintenance_api_v2_maintenance_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/maintenance/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Archive Maintenance */
        delete: operations["archive_maintenance_api_v2_maintenance__item_id__delete"];
        options?: never;
        head?: never;
        /** Update Maintenance */
        patch: operations["update_maintenance_api_v2_maintenance__item_id__patch"];
        trace?: never;
    };
    "/api/v2/maintenance/{item_id}/done": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark Done */
        post: operations["mark_done_api_v2_maintenance__item_id__done_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/body-metrics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Metrics */
        get: operations["list_metrics_api_v2_body_metrics_get"];
        put?: never;
        /** Create Metric */
        post: operations["create_metric_api_v2_body_metrics_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/body-metrics/{metric_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Metric */
        delete: operations["delete_metric_api_v2_body_metrics__metric_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/media/lookup": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Lookup
         * @description Подсказка по названию: только кино и сериалы.
         *
         *     Книги и игры из медиалога убраны — искать для них нечего.
         *     Требует входа: запрос идёт в Кинопоиск с нашим платным ключом, без
         *     авторизации им мог бы пользоваться кто угодно.
         */
        get: operations["lookup_api_v2_media_lookup_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/media/kp-premiere": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Kp Premiere
         * @description Fetch Russian and world premiere dates for a Kinopoisk film.
         *
         *     Требует входа — см. lookup.
         */
        get: operations["kp_premiere_api_v2_media_kp_premiere_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/media": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Media */
        get: operations["list_media_api_v2_media_get"];
        put?: never;
        /** Create Media */
        post: operations["create_media_api_v2_media_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/media/{entry_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Media */
        delete: operations["delete_media_api_v2_media__entry_id__delete"];
        options?: never;
        head?: never;
        /** Update Media */
        patch: operations["update_media_api_v2_media__entry_id__patch"];
        trace?: never;
    };
    "/api/v2/media/{entry_id}/kp-refresh": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Kp Refresh
         * @description Re-fetch premiere/episode data from Kinopoisk and update the entry.
         */
        post: operations["kp_refresh_api_v2_media__entry_id__kp_refresh_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/collection/categories": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Categories */
        get: operations["list_categories_api_v2_collection_categories_get"];
        put?: never;
        /** Create Category */
        post: operations["create_category_api_v2_collection_categories_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/collection/categories/{category_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Category */
        delete: operations["delete_category_api_v2_collection_categories__category_id__delete"];
        options?: never;
        head?: never;
        /** Update Category */
        patch: operations["update_category_api_v2_collection_categories__category_id__patch"];
        trace?: never;
    };
    "/api/v2/collection/items": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Items */
        get: operations["list_items_api_v2_collection_items_get"];
        put?: never;
        /** Create Item */
        post: operations["create_item_api_v2_collection_items_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/collection/items/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Item */
        delete: operations["delete_item_api_v2_collection_items__item_id__delete"];
        options?: never;
        head?: never;
        /** Update Item */
        patch: operations["update_item_api_v2_collection_items__item_id__patch"];
        trace?: never;
    };
    "/api/v2/collection/items/{item_id}/price-history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Price History */
        get: operations["get_price_history_api_v2_collection_items__item_id__price_history_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/collection/actualize-prices": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Actualize Prices */
        post: operations["actualize_prices_api_v2_collection_actualize_prices_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/collection/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Summary */
        get: operations["get_summary_api_v2_collection_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/collection/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Check Presence
         * @description Есть ли уже такое в коллекции.
         *
         *     Вопрос возникает в магазине, а не дома: «я это уже покупал или
         *     путаю?». Поэтому ищем по всему, чем предмет может быть опознан —
         *     названию, серийному номеру, номеру карты, номиналу, — и в придачу
         *     показываем карты каталога с пометкой, сколько таких уже есть.
         */
        get: operations["check_presence_api_v2_collection_check_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/collection/pokemon-cards/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Search Pokemon Cards */
        get: operations["search_pokemon_cards_api_v2_collection_pokemon_cards_search_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/ai-ops/parse": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Parse Text */
        post: operations["parse_text_api_v2_ai_ops_parse_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/ai-ops/{parse_id}/resolve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resolve Parse */
        post: operations["resolve_parse_api_v2_ai_ops__parse_id__resolve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/ai-ops/history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List History */
        get: operations["list_history_api_v2_ai_ops_history_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/ai-ops/rules": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Rules */
        get: operations["list_rules_api_v2_ai_ops_rules_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/ai-ops/rules/{rule_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Rule */
        delete: operations["delete_rule_api_v2_ai_ops_rules__rule_id__delete"];
        options?: never;
        head?: never;
        /** Patch Rule */
        patch: operations["patch_rule_api_v2_ai_ops_rules__rule_id__patch"];
        trace?: never;
    };
    "/api/v2/ai-ops/bank-refs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Bank Refs */
        get: operations["list_bank_refs_api_v2_ai_ops_bank_refs_get"];
        put?: never;
        /** Create Bank Ref */
        post: operations["create_bank_ref_api_v2_ai_ops_bank_refs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/ai-ops/bank-refs/{ref_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Bank Ref */
        delete: operations["delete_bank_ref_api_v2_ai_ops_bank_refs__ref_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/cashback/categories": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Categories */
        get: operations["list_categories_api_v2_cashback_categories_get"];
        put?: never;
        /** Create Category */
        post: operations["create_category_api_v2_cashback_categories_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/cashback/categories/{category_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Category */
        delete: operations["delete_category_api_v2_cashback_categories__category_id__delete"];
        options?: never;
        head?: never;
        /** Rename Category */
        patch: operations["rename_category_api_v2_cashback_categories__category_id__patch"];
        trace?: never;
    };
    "/api/v2/cashback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Month */
        get: operations["get_month_api_v2_cashback_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/cashback/entries": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Entry */
        post: operations["create_entry_api_v2_cashback_entries_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/cashback/entries/{entry_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Entry */
        delete: operations["delete_entry_api_v2_cashback_entries__entry_id__delete"];
        options?: never;
        head?: never;
        /** Update Entry */
        patch: operations["update_entry_api_v2_cashback_entries__entry_id__patch"];
        trace?: never;
    };
    "/api/v2/widget-token": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Or Create Token */
        get: operations["get_or_create_token_api_v2_widget_token_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/widget-token/regenerate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Regenerate Token */
        post: operations["regenerate_token_api_v2_widget_token_regenerate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/widget/{kind}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Widget */
        get: operations["get_widget_api_v2_widget__kind__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/system/version": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Version
         * @description Какой коммит сейчас работает. Без входа: его сверяет deploy_prod.sh
         *     после выкладки, а номер коммита публичного репозитория — не секрет.
         */
        get: operations["version_api_v2_system_version_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/system/backup-status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Backup Status
         * @description Состояние бэкапа. Только для админа — это про сервер, а не про данные.
         */
        get: operations["backup_status_api_v2_system_backup_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/system/errors": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Recent Errors
         * @description Ошибки и медленные запросы за сутки. Только для админа.
         *
         *     Ошибки — всех источников: сервер, само приложение (браузер / PWA на
         *     iPhone) и фоновые задачи. Раньше они уходили в stdout или никуда —
         *     поломку статистики бюджета так и нашли, случайно наткнувшись на пустую
         *     страницу.
         */
        get: operations["recent_errors_api_v2_system_errors_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/system/client-errors": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Client Error
         * @description Ошибка из браузера / PWA → журнал ошибок (source=frontend).
         *
         *     Без этого ошибка на iPhone была видна только на самом iPhone. Ответ
         *     всегда 204: сверх лимита (зациклившаяся ошибка) записи просто
         *     отбрасываются — клиенту об этом знать незачем.
         */
        post: operations["client_error_api_v2_system_client_errors_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/system/csp-report": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Csp Report
         * @description Нарушение Content-Security-Policy → журнал ошибок (source=csp).
         *
         *     Политика включена (frontend/next.config.ts): браузер блокирует всё, что
         *     не в списке, и сообщает сюда. Запись здесь — значит что-то на странице
         *     не загрузилось или не выполнилось.
         */
        post: operations["csp_report_api_v2_system_csp_report_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/system/notifications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Notifications Health
         * @description Доходят ли уведомления. Для каждого пользователя свой ответ — у всех
         *     свой бот, и обрыв у одного не виден другому.
         *
         *     Повод: заблокированный в Telegram бот месяцами ронял все уведомления, а
         *     приложение показывало, что всё нормально.
         */
        get: operations["notifications_health_api_v2_system_notifications_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/stats/money": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Stats Money */
        get: operations["stats_money_api_v2_stats_money_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/stats/money/breakdown": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Stats Money Breakdown
         * @description Записи, из которых сложен показатель: только просмотр.
         */
        get: operations["stats_money_breakdown_api_v2_stats_money_breakdown_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/stats/tasks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Stats Tasks */
        get: operations["stats_tasks_api_v2_stats_tasks_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/stats/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Stats Events */
        get: operations["stats_events_api_v2_stats_events_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v2/stats/habits": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Stats Habits */
        get: operations["stats_habits_api_v2_stats_habits_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** ActivityOut */
        ActivityOut: {
            /** Activity Index */
            activity_index: number;
            /** Trend Delta */
            trend_delta: number;
            /** Points 7D */
            points_7d: number;
            /** Points Prev 7D */
            points_prev_7d: number;
            /** Points 30D Total */
            points_30d_total: number;
            /** Points 30D Avg */
            points_30d_avg: number;
            /** Best Day Date 30D */
            best_day_date_30d: string | null;
            /** Best Day Points 30D */
            best_day_points_30d: number;
        };
        /** ActualizeBalanceRequest */
        ActualizeBalanceRequest: {
            /** Target Balance */
            target_balance: string;
        };
        /** ActualizeItem */
        ActualizeItem: {
            /** Item Id */
            item_id: number;
            /** New Value */
            new_value: number;
            /** Note */
            note?: string | null;
        };
        /** ActualizeRequest */
        ActualizeRequest: {
            /** Items */
            items: components["schemas"]["ActualizeItem"][];
            /** Valued At */
            valued_at?: string | null;
        };
        /** AddEventReminderRequest */
        AddEventReminderRequest: {
            /**
             * Mode
             * @default offset
             */
            mode: string;
            /** Offset Minutes */
            offset_minutes?: number | null;
            /** Fixed Time */
            fixed_time?: string | null;
            /**
             * Channel
             * @default ui
             */
            channel: string;
        };
        /** AddMemberRequest */
        AddMemberRequest: {
            /** Contact Id */
            contact_id: number;
            /** Payment Per Month */
            payment_per_month?: number | null;
            /** Paid Until */
            paid_until?: string | null;
        };
        /** AddReminderRequest */
        AddReminderRequest: {
            /**
             * Reminder Kind
             * @default OFFSET
             */
            reminder_kind: string;
            /** Offset Minutes */
            offset_minutes?: number | null;
            /** Fixed Time */
            fixed_time?: string | null;
        };
        /** AggregateRequest */
        AggregateRequest: {
            /** Operation Type */
            operation_type: string;
            /**
             * Period
             * @enum {string}
             */
            period: "year" | "quarter" | "month";
            /**
             * Category Ids
             * @default []
             */
            category_ids: number[];
            /** Wallet Id */
            wallet_id?: number | null;
        };
        /** AggregateResponse */
        AggregateResponse: {
            /** Total */
            total: string;
            /** Currency */
            currency: string;
            /** Period Label */
            period_label: string;
            /** Prev Total */
            prev_total: string;
            /** Prev Period Label */
            prev_period_label: string;
            /** Tx Count */
            tx_count: number;
        };
        /**
         * AmountChangeIn
         * @description Строка графика сумм: с даты effective_from (ГГГГ-ММ-ДД) — сумма amount.
         */
        AmountChangeIn: {
            /** Effective From */
            effective_from: string;
            /** Amount */
            amount: string;
        };
        /** AmountChangeOut */
        AmountChangeOut: {
            /** Effective From */
            effective_from: string;
            /** Amount */
            amount: string;
        };
        /** AttachmentItem */
        AttachmentItem: {
            /** Id */
            id: number;
            /** Original Filename */
            original_filename: string;
            /** File Size */
            file_size: number;
            /** Mime Type */
            mime_type: string;
            /** Url */
            url: string;
            /** Uploaded At */
            uploaded_at: string;
        };
        /** AuthLoginIn */
        AuthLoginIn: {
            /** Email */
            email: string;
            /** Password */
            password: string;
        };
        /** AuthLoginOut */
        AuthLoginOut: {
            /** Email */
            email: string;
        };
        /** AuthOkOut */
        AuthOkOut: {
            /**
             * Ok
             * @default true
             */
            ok: boolean;
        };
        /** AuthPasswordIn */
        AuthPasswordIn: {
            /** Current Password */
            current_password: string;
            /** New Password */
            new_password: string;
        };
        /** AuthResetIn */
        AuthResetIn: {
            /** Token */
            token: string;
            /** New Password */
            new_password: string;
        };
        /** AuthRevokedOut */
        AuthRevokedOut: {
            /** Revoked */
            revoked: number;
        };
        /** AuthSessionOut */
        AuthSessionOut: {
            /** Id */
            id: number;
            /** Device */
            device: string;
            /** Ip */
            ip: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Last Seen At
             * Format: date-time
             */
            last_seen_at: string;
            /** Current */
            current: boolean;
        };
        /** BackupStatusOut */
        BackupStatusOut: {
            /** Configured */
            configured: boolean;
            /** Healthy */
            healthy: boolean;
            /** Problem */
            problem: string | null;
            /** Last Run At */
            last_run_at: string | null;
            /** Age Hours */
            age_hours: number | null;
            /** Size Text */
            size_text: string | null;
            /**
             * Offsite Ok
             * @default false
             */
            offsite_ok: boolean;
            /**
             * Config Ok
             * @default false
             */
            config_ok: boolean;
        };
        /** BadgeResponse */
        BadgeResponse: {
            /** Unread Count */
            unread_count: number;
        };
        /** BankRefCreate */
        BankRefCreate: {
            /** Wallet Id */
            wallet_id: number;
            /** Ref Type */
            ref_type: string;
            /** Ref Digits */
            ref_digits: string;
        };
        /** BankRefOut */
        BankRefOut: {
            /** Id */
            id: number;
            /** Wallet Id */
            wallet_id: number;
            /** Wallet Title */
            wallet_title: string;
            /** Ref Type */
            ref_type: string;
            /** Ref Digits */
            ref_digits: string;
        };
        /** BodyMetricCreate */
        BodyMetricCreate: {
            /** Metric Type */
            metric_type: string;
            /** Value */
            value: number;
            /** Value2 */
            value2?: number | null;
            /** Recorded At */
            recorded_at?: string | null;
            /** Note */
            note?: string | null;
        };
        /** BodyMetricOut */
        BodyMetricOut: {
            /** Id */
            id: number;
            /** Metric Type */
            metric_type: string;
            /** Value */
            value: number;
            /** Value2 */
            value2: number | null;
            /**
             * Recorded At
             * Format: date
             */
            recorded_at: string;
            /** Note */
            note: string | null;
        };
        /** Body_upload_attachment_api_v2_tasks__task_id__attachments_post */
        Body_upload_attachment_api_v2_tasks__task_id__attachments_post: {
            /**
             * File
             * Format: binary
             */
            file: string;
        };
        /** Body_upload_image_api_v2_lists_items__item_id__image_post */
        Body_upload_image_api_v2_lists_items__item_id__image_post: {
            /**
             * File
             * Format: binary
             */
            file: string;
        };
        /** BudgetClosureOut */
        BudgetClosureOut: {
            /**
             * Entity Type
             * @enum {string}
             */
            entity_type: "category" | "goal" | "withdrawal";
            /** Entity Id */
            entity_id: number;
            /** Year */
            year: number;
            /** Month */
            month: number;
        };
        /** BudgetMatrixOut */
        BudgetMatrixOut: {
            /**
             * Grain
             * @enum {string}
             */
            grain: "day" | "week" | "month" | "year";
            /** Range Count */
            range_count: number;
            /** Periods */
            periods: components["schemas"]["MatrixPeriod"][];
            /** Income Rows */
            income_rows: components["schemas"]["MatrixCategoryRow"][];
            /** Expense Rows */
            expense_rows: components["schemas"]["MatrixCategoryRow"][];
            other_income: components["schemas"]["MatrixSection"];
            other_expense: components["schemas"]["MatrixSection"];
            income_totals: components["schemas"]["MatrixSection"];
            expense_totals: components["schemas"]["MatrixSection"];
            result: components["schemas"]["MatrixResult"];
            /** Goal Rows */
            goal_rows: components["schemas"]["MatrixGoalRow"][];
            goal_totals: components["schemas"]["MatrixSection"];
            /** Credit Row */
            credit_row: null;
            /** Withdrawal Rows */
            withdrawal_rows: components["schemas"]["MatrixGoalRow"][];
            withdrawal_totals: components["schemas"]["MatrixSection"];
            debt_lent: components["schemas"]["MatrixDebtSection"];
            debt_borrowed: components["schemas"]["MatrixDebtSection"];
            /** Avg Months */
            avg_months: number;
            /** Wallet Balance */
            wallet_balance: number;
            /**
             * Hidden Category Ids
             * @default []
             */
            hidden_category_ids: number[];
            /**
             * Hidden Goal Ids
             * @default []
             */
            hidden_goal_ids: number[];
            /**
             * Hidden Withdrawal Goal Ids
             * @default []
             */
            hidden_withdrawal_goal_ids: number[];
        };
        /** BudgetPlanLine */
        BudgetPlanLine: {
            /** Category Id */
            category_id: number;
            /** Kind */
            kind: string;
            /** Plan Amount */
            plan_amount: string;
            /** Note */
            note?: string | null;
        };
        /** BudgetPlanSplitIn */
        BudgetPlanSplitIn: {
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Category Id */
            category_id: number;
            /**
             * Kind
             * @enum {string}
             */
            kind: "INCOME" | "EXPENSE";
            /**
             * Plan Part1
             * @description Сумма 1-й части месяца от всего плана клетки; null — не делить. 2-я часть — остаток плана, её не храним.
             */
            plan_part1: number | null;
            /** Variant Id */
            variant_id?: number | null;
        };
        /** BudgetPlannedOpOut */
        BudgetPlannedOpOut: {
            /** Occurrence Id */
            occurrence_id: number;
            /** Template Id */
            template_id: number;
            /** Title */
            title: string;
            /**
             * Date
             * @description Дата платежа с учётом переноса — по ней он попал в месяц.
             */
            date: string;
            /** Scheduled Date */
            scheduled_date: string;
            /**
             * Status
             * @description ACTIVE / DONE (пропущенные в план не входят).
             */
            status: string;
            /**
             * Amount
             * @description Сумма платежа: своя, иначе по графику шаблона.
             */
            amount: number | null;
            /**
             * Template Amount
             * @description Сумма повторов на дату платежа — «обычно …».
             */
            template_amount: number | null;
            next_amount_change: components["schemas"]["PlannedAmountChangeOut"] | null;
            /** Op Kind */
            op_kind: string;
            /** Op Kind Label */
            op_kind_label: string;
            /** Category Id */
            category_id: number | null;
            /** Category Title */
            category_title: string | null;
            /** Wallet Id */
            wallet_id: number | null;
        };
        /** CapitalGoalIn */
        CapitalGoalIn: {
            /** Target Amount */
            target_amount: number | string;
            /**
             * Target Date
             * Format: date
             */
            target_date: string;
            /**
             * Restart
             * @default false
             */
            restart: boolean;
        };
        /** CapitalGoalOut */
        CapitalGoalOut: {
            /** Target Amount */
            target_amount: number;
            /**
             * Target Date
             * Format: date
             */
            target_date: string;
            /** Start Amount */
            start_amount: number;
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
        };
        /** CapitalGoalState */
        CapitalGoalState: {
            goal: components["schemas"]["CapitalGoalOut"] | null;
            /** Current Capital */
            current_capital: number;
            /** Delta Day */
            delta_day: number | null;
            /** Delta Week */
            delta_week: number | null;
            /** Delta Month */
            delta_month: number | null;
            /**
             * History
             * @default []
             */
            history: components["schemas"]["CapitalPoint"][];
            /** Pace Per Month */
            pace_per_month: number | null;
            /** Pace Months Used */
            pace_months_used: number | null;
            /** Remaining */
            remaining: number | null;
            /** Progress */
            progress: number | null;
            /** Progress Pct */
            progress_pct: number | null;
            /** Delta Day Pp */
            delta_day_pp: number | null;
            /** Delta Week Pp */
            delta_week_pp: number | null;
            /** Delta Month Pp */
            delta_month_pp: number | null;
            /** Days Left */
            days_left: number | null;
            /** Months Left */
            months_left: number | null;
            /** Need Per Month */
            need_per_month: number | null;
            /** Forecast Date */
            forecast_date: string | null;
            /** On Track */
            on_track: boolean | null;
        };
        /** CapitalPoint */
        CapitalPoint: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Value */
            value: number;
        };
        /** CarryOverOut */
        CarryOverOut: {
            /** Created */
            created: number;
            /** To Year */
            to_year: number;
        };
        /** CarryOverRequest */
        CarryOverRequest: {
            /** From Year */
            from_year: number;
        };
        /** CashbackCardOut */
        CashbackCardOut: {
            /** Wallet Id */
            wallet_id: number;
            /** Title */
            title: string;
            /** Entries */
            entries: components["schemas"]["CashbackEntryOut"][];
        };
        /** CashbackCategoryOut */
        CashbackCategoryOut: {
            /** Id */
            id: number;
            /** Title */
            title: string;
        };
        /** CashbackEntryOut */
        CashbackEntryOut: {
            /** Id */
            id: number;
            /** Category Id */
            category_id: number;
            /** Category Title */
            category_title: string;
            /** Percent */
            percent: string;
            /** Is Best */
            is_best: boolean;
            /** Is Outranked */
            is_outranked: boolean;
        };
        /** CashbackMonthOut */
        CashbackMonthOut: {
            /** Month */
            month: string;
            /** Cards */
            cards: components["schemas"]["CashbackCardOut"][];
        };
        /** CategoryCreate */
        CategoryCreate: {
            /** Name */
            name: string;
            /** Emoji */
            emoji?: string | null;
            /**
             * Tracking Type
             * @default name
             */
            tracking_type: string;
            /**
             * Sort Order
             * @default 0
             */
            sort_order: number;
        };
        /** CategoryIn */
        CategoryIn: {
            /** Title */
            title: string;
        };
        /** CategoryOut */
        CategoryOut: {
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Emoji */
            emoji: string | null;
            /** Tracking Type */
            tracking_type: string;
            /** Sort Order */
            sort_order: number;
            /** Item Count */
            item_count: number;
            /** Total Value */
            total_value: number;
        };
        /** CategoryUpdate */
        CategoryUpdate: {
            /** Name */
            name?: string | null;
            /** Emoji */
            emoji?: string | null;
            /** Sort Order */
            sort_order?: number | null;
        };
        /**
         * CheckCard
         * @description Карта из каталога: есть ли она уже в коллекции.
         */
        CheckCard: {
            /** Card Id */
            card_id: string;
            /** Name */
            name: string;
            /** Set Name */
            set_name: string;
            /** Number */
            number: string;
            /** Rarity */
            rarity: string | null;
            /** Image Url Small */
            image_url_small: string | null;
            /** Owned Count */
            owned_count: number;
        };
        /**
         * CheckMatch
         * @description Уже имеющийся предмет, похожий на искомый.
         */
        CheckMatch: {
            /** Item Id */
            item_id: number;
            /** Title */
            title: string;
            /** Subtitle */
            subtitle: string | null;
            /** Category Id */
            category_id: number;
            /** Category Name */
            category_name: string;
            /** Image Url */
            image_url: string | null;
        };
        /** CheckResult */
        CheckResult: {
            /** Query */
            query: string;
            /** Matches */
            matches: components["schemas"]["CheckMatch"][];
            /** Cards */
            cards: components["schemas"]["CheckCard"][];
        };
        /** ClientErrorIn */
        ClientErrorIn: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "error" | "unhandledrejection" | "react";
            /** Message */
            message: string;
            /** Stack */
            stack?: string | null;
            /** Url */
            url?: string | null;
            /** Version */
            version?: string | null;
        };
        /** ClosureToggleBody */
        ClosureToggleBody: {
            /** Entity Type */
            entity_type: string;
            /** Entity Id */
            entity_id: number;
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Closed */
            closed: boolean;
        };
        /** CollectionSummary */
        CollectionSummary: {
            /** Total Acquisition */
            total_acquisition: number;
            /** Total Current Value */
            total_current_value: number;
            /** Total Roi Pct */
            total_roi_pct: number | null;
            /** Item Count */
            item_count: number;
            /** Wallet Id */
            wallet_id: number | null;
        };
        /** CompensateRequest */
        CompensateRequest: {
            /** Member Id */
            member_id: number;
            /** Wallet Id */
            wallet_id: number;
            /** Amount */
            amount: string;
            /** New Paid Until */
            new_paid_until: string;
        };
        /** ContactCreate */
        ContactCreate: {
            /** Name */
            name: string;
        };
        /** ContactItem */
        ContactItem: {
            /** Id */
            id: number;
            /** Name */
            name: string;
        };
        /**
         * ContinuePlanBody
         * @description Следующий цикл той же покупки с уточнённой суммой.
         */
        ContinuePlanBody: {
            /** Target Amount */
            target_amount: string;
            /** Start Month */
            start_month: string;
            /** Target Month */
            target_month: string;
            /** Title */
            title?: string | null;
        };
        /** CountItemOut */
        CountItemOut: {
            /** Id */
            id: number | null;
            /** Title */
            title: string;
            /** Emoji */
            emoji: string | null;
            /** Count */
            count: number;
            /** Share */
            share: number;
        };
        /** CounterOut */
        CounterOut: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Emoji */
            emoji: string | null;
            /** Mode */
            mode: string;
            /** Source Category Id */
            source_category_id: number | null;
            /** Period Type */
            period_type: string;
            /** Sort Order */
            sort_order: number;
            /** Current Count */
            current_count: number;
            /** Previous Count */
            previous_count: number;
            /** Current Label */
            current_label: string;
            /** Previous Label */
            previous_label: string;
        };
        /** CreateCounterRequest */
        CreateCounterRequest: {
            /** Title */
            title: string;
            /** Emoji */
            emoji?: string | null;
            /**
             * Mode
             * @default manual
             */
            mode: string;
            /** Source Category Id */
            source_category_id?: number | null;
            /**
             * Period Type
             * @default year
             */
            period_type: string;
        };
        /** CreateEventRequest */
        CreateEventRequest: {
            /** Title */
            title: string;
            /** Start Date */
            start_date: string;
            /** Start Time */
            start_time?: string | null;
            /** End Date */
            end_date?: string | null;
            /** End Time */
            end_time?: string | null;
            /** Description */
            description?: string | null;
            /** Category Id */
            category_id?: number | null;
            /** Birth Year */
            birth_year?: number | null;
            /** Freq */
            freq?: string | null;
            /** Start Date Rule */
            start_date_rule?: string | null;
            /** Until Date */
            until_date?: string | null;
            /** Rec Weekdays */
            rec_weekdays?: string | null;
            /** Rec Day */
            rec_day?: number | null;
            /** Rec Month */
            rec_month?: number | null;
            /** Rec Day Yearly */
            rec_day_yearly?: number | null;
            /** Rec Interval */
            rec_interval?: number | null;
            /** Reminder Offset */
            reminder_offset?: number | null;
        };
        /** CreateFinCategoryRequest */
        CreateFinCategoryRequest: {
            /** Title */
            title: string;
            /** Category Type */
            category_type: string;
            /** Parent Id */
            parent_id?: number | null;
        };
        /** CreateGoalBody */
        CreateGoalBody: {
            /** Title */
            title: string;
            /** Currency */
            currency: string;
            /** Target Amount */
            target_amount?: string | null;
        };
        /** CreateGroupRequest */
        CreateGroupRequest: {
            /** Title */
            title: string;
            /** Color */
            color?: string | null;
        };
        /** CreateHabitRequest */
        CreateHabitRequest: {
            /** Title */
            title: string;
            /**
             * Freq
             * @default DAILY
             */
            freq: string;
            /**
             * Interval
             * @default 1
             */
            interval: number;
            /** Start Date */
            start_date?: string | null;
            /** Active Until */
            active_until?: string | null;
            /** By Weekday */
            by_weekday?: string | null;
            /** By Monthday */
            by_monthday?: number | null;
            /**
             * Level
             * @default 1
             */
            level: number;
            /** Category Id */
            category_id?: number | null;
            /** Note */
            note?: string | null;
            /** Reminder Time */
            reminder_time?: string | null;
            /**
             * Habit Type
             * @default binary
             */
            habit_type: string;
            /** Target Count */
            target_count?: number | null;
            /** Unit Label */
            unit_label?: string | null;
        };
        /** CreateItemRequest */
        CreateItemRequest: {
            /** Title */
            title: string;
            /** Group Id */
            group_id?: number | null;
            /** Note */
            note?: string | null;
            /** Url */
            url?: string | null;
            /** Image Url */
            image_url?: string | null;
            /** Price */
            price?: number | null;
            /**
             * Currency
             * @default RUB
             */
            currency: string;
            /** Want By */
            want_by?: string | null;
        };
        /** CreateListRequest */
        CreateListRequest: {
            /** Title */
            title: string;
            /** List Type */
            list_type: string;
            /** Description */
            description?: string | null;
            /** Budget Amount */
            budget_amount?: string | null;
            /** Period From */
            period_from?: string | null;
            /** Period To */
            period_to?: string | null;
        };
        /** CreatePlanItemRequest */
        CreatePlanItemRequest: {
            /** Title */
            title: string;
            /** Amount */
            amount: string;
            /** Sort Order */
            sort_order?: number | null;
        };
        /** CreateSubscriptionRequest */
        CreateSubscriptionRequest: {
            /** Name */
            name: string;
            /** Expense Category Id */
            expense_category_id: number;
            /** Income Category Id */
            income_category_id: number;
        };
        /** CreateTaskPresetRequest */
        CreateTaskPresetRequest: {
            /** Name */
            name: string;
            /** Title Template */
            title_template: string;
            /** Description Template */
            description_template?: string | null;
            /** Default Task Category Id */
            default_task_category_id?: number | null;
        };
        /** CreateTaskRequest */
        CreateTaskRequest: {
            /**
             * Mode
             * @default once
             */
            mode: string;
            /** Title */
            title: string;
            /** Note */
            note?: string | null;
            /** Category Id */
            category_id?: number | null;
            /**
             * Due Kind
             * @default NONE
             */
            due_kind: string;
            /** Due Date */
            due_date?: string | null;
            /** Due Time */
            due_time?: string | null;
            /** Due Start Time */
            due_start_time?: string | null;
            /** Due End Time */
            due_end_time?: string | null;
            /** Reminders */
            reminders?: {
                [key: string]: unknown;
            }[] | null;
            /** Multi Dates */
            multi_dates?: string | null;
            /**
             * Requires Expense
             * @default false
             */
            requires_expense: boolean;
            /** Suggested Expense Category Id */
            suggested_expense_category_id?: number | null;
            /** Suggested Amount */
            suggested_amount?: string | null;
            /** List Id */
            list_id?: number | null;
            /** Year Goal Id */
            year_goal_id?: number | null;
            /** Freq */
            freq?: string | null;
            /**
             * Interval
             * @default 1
             */
            interval: number;
            /** Start Date */
            start_date?: string | null;
            /** Active Until */
            active_until?: string | null;
            /** By Weekday */
            by_weekday?: string | null;
            /** By Monthday */
            by_monthday?: number | null;
            /**
             * Anchor
             * @default SCHEDULE
             */
            anchor: string;
        };
        /** CreateTransactionRequest */
        CreateTransactionRequest: {
            /** Operation Type */
            operation_type: string;
            /** Amount */
            amount: string;
            /**
             * Description
             * @default
             */
            description: string;
            /** Occurred At */
            occurred_at?: string | null;
            /** Wallet Id */
            wallet_id?: number | null;
            /** Category Id */
            category_id?: number | null;
            /** From Wallet Id */
            from_wallet_id?: number | null;
            /** To Wallet Id */
            to_wallet_id?: number | null;
            /** From Goal Id */
            from_goal_id?: number | null;
            /** To Goal Id */
            to_goal_id?: number | null;
            /** Debt Id */
            debt_id?: number | null;
            /** Sub Subscription Id */
            sub_subscription_id?: number | null;
            /** Sub Payer Type */
            sub_payer_type?: string | null;
            /** Sub Member Id */
            sub_member_id?: number | null;
            /** Sub Start Date */
            sub_start_date?: string | null;
            /** Sub End Date */
            sub_end_date?: string | null;
            /** List Id */
            list_id?: number | null;
            /** Budget Month */
            budget_month?: string | null;
            /** Suggested Category Id */
            suggested_category_id?: number | null;
        };
        /** CreateWalletRequest */
        CreateWalletRequest: {
            /** Title */
            title: string;
            /**
             * Wallet Type
             * @default REGULAR
             */
            wallet_type: string;
            /**
             * Currency
             * @default RUB
             */
            currency: string;
            /**
             * Initial Balance
             * @default 0
             */
            initial_balance: string;
        };
        /** CreateWorkCategoryRequest */
        CreateWorkCategoryRequest: {
            /** Title */
            title: string;
            /** Emoji */
            emoji?: string | null;
        };
        /** DailyXpOut */
        DailyXpOut: {
            /** Date Str */
            date_str: string;
            /** Day */
            day: number;
            /** Xp */
            xp: number;
        };
        /** DashboardItem */
        DashboardItem: {
            /** Kind */
            kind: string;
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Date */
            date: string | null;
            /** Time */
            time: string | null;
            /** Is Done */
            is_done: boolean;
            /** Is Overdue */
            is_overdue: boolean;
            /** Category Emoji */
            category_emoji: string | null;
            /** Category Name */
            category_name: string | null;
            /** Meta */
            meta: {
                [key: string]: unknown;
            };
        };
        /** DashboardResponse */
        DashboardResponse: {
            today: components["schemas"]["TodayBlock"];
            /** Upcoming Payments */
            upcoming_payments: components["schemas"]["UpcomingPayment"][];
            /** Financial Summary */
            financial_summary: {
                [key: string]: components["schemas"]["FinancialCurrencyBlock"];
            };
            fin_state: components["schemas"]["FinStateBlock"];
            /** Feed */
            feed: components["schemas"]["FeedGroup"][];
            level: components["schemas"]["LevelBlock"] | null;
            /** Week Events */
            week_events: components["schemas"]["WeekEvent"][];
            /** Expiring Subs */
            expiring_subs: components["schemas"]["ExpiringSub"][];
            /**
             * Expiring Docs
             * @default []
             */
            expiring_docs: components["schemas"]["ExpiringDoc"][];
            /** Shopping List Id */
            shopping_list_id: number | null;
            /**
             * Shopping Items
             * @default []
             */
            shopping_items: components["schemas"]["ShoppingItem"][];
        };
        /** DayValueOut */
        DayValueOut: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Value */
            value: number;
        };
        /** DebtIn */
        DebtIn: {
            /** Direction */
            direction: string;
            /** Counterparty */
            counterparty: string;
            /** Contact Id */
            contact_id?: number | null;
            /** Amount */
            amount: string;
            /**
             * Currency
             * @default RUB
             */
            currency: string;
            /** Opened Date */
            opened_date?: string | null;
            /** Due Date */
            due_date?: string | null;
            /**
             * Note
             * @default
             */
            note: string;
        };
        /** DebtOut */
        DebtOut: {
            /** Debt Id */
            debt_id: number;
            /**
             * Direction
             * @enum {string}
             */
            direction: "LENT" | "BORROWED";
            /** Counterparty */
            counterparty: string;
            /** Contact Id */
            contact_id: number | null;
            /** Amount */
            amount: number;
            /** Paid */
            paid: number;
            /** Remaining */
            remaining: number;
            /** Currency */
            currency: string;
            /**
             * Opened Date
             * Format: date
             */
            opened_date: string;
            /** Due Date */
            due_date: string | null;
            /** Note */
            note: string;
            /**
             * Status
             * @enum {string}
             */
            status: "OPEN" | "CLOSED";
            /** Overdue */
            overdue: boolean;
            /** Payments */
            payments: components["schemas"]["DebtPaymentOut"][];
        };
        /** DebtPatch */
        DebtPatch: {
            /** Counterparty */
            counterparty?: string | null;
            /** Contact Id */
            contact_id?: number | null;
            /** Amount */
            amount?: string | null;
            /** Due Date */
            due_date?: string | null;
            /** Note */
            note?: string | null;
        };
        /** DebtPaymentOut */
        DebtPaymentOut: {
            /** Payment Id */
            payment_id: number;
            /** Amount */
            amount: number;
            /**
             * Paid Date
             * Format: date
             */
            paid_date: string;
            /** Note */
            note: string;
            /** From Operation */
            from_operation: boolean;
        };
        /** DebtTotals */
        DebtTotals: {
            /** Lent */
            lent: number;
            /** Borrowed */
            borrowed: number;
        };
        /** DebtsPage */
        DebtsPage: {
            /** Totals */
            totals: {
                [key: string]: components["schemas"]["DebtTotals"];
            };
            /** Items */
            items: components["schemas"]["DebtOut"][];
        };
        /** DocumentCreate */
        DocumentCreate: {
            /** Title */
            title: string;
            /** Doc Type */
            doc_type?: string | null;
            /** Issued Date */
            issued_date?: string | null;
            /**
             * Expiry Date
             * Format: date
             */
            expiry_date: string;
            /**
             * Notify Days Before
             * @default 30
             */
            notify_days_before: number | null;
            /** Note */
            note?: string | null;
        };
        /** DocumentOut */
        DocumentOut: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Doc Type */
            doc_type: string | null;
            /** Issued Date */
            issued_date: string | null;
            /**
             * Expiry Date
             * Format: date
             */
            expiry_date: string;
            /** Notify Days Before */
            notify_days_before: number | null;
            /** Note */
            note: string | null;
            /** Is Archived */
            is_archived: boolean;
            /** Days Until Expiry */
            days_until_expiry: number;
            /** Is Expired */
            is_expired: boolean;
        };
        /** DocumentUpdate */
        DocumentUpdate: {
            /** Title */
            title?: string | null;
            /** Doc Type */
            doc_type?: string | null;
            /** Issued Date */
            issued_date?: string | null;
            /** Expiry Date */
            expiry_date?: string | null;
            /** Notify Days Before */
            notify_days_before?: number | null;
            /** Note */
            note?: string | null;
        };
        /** EntryIn */
        EntryIn: {
            /** Wallet Id */
            wallet_id: number;
            /** Percent */
            percent: number | string;
            /** Month */
            month?: string | null;
            /** Category Id */
            category_id?: number | null;
            /** Category Title */
            category_title?: string | null;
        };
        /** EntryPatch */
        EntryPatch: {
            /** Percent */
            percent?: number | string | null;
            /** Category Id */
            category_id?: number | null;
        };
        /**
         * ErrorGroup
         * @description Одинаковые ошибки за сутки — одной строкой: сколько раз и когда последняя.
         */
        ErrorGroup: {
            /** Source */
            source: string;
            /** Method */
            method: string;
            /** Path */
            path: string;
            /** Message */
            message: string;
            /** Count */
            count: number;
            /**
             * Last At
             * Format: date-time
             */
            last_at: string;
        };
        /** ErrorItem */
        ErrorItem: {
            /**
             * Occurred At
             * Format: date-time
             */
            occurred_at: string;
            /** Source */
            source: string;
            /** Method */
            method: string;
            /** Path */
            path: string;
            /** Message */
            message: string;
        };
        /** ErrorsOut */
        ErrorsOut: {
            /** Count 24H */
            count_24h: number;
            /** By Source */
            by_source: {
                [key: string]: number;
            };
            /** Recent */
            recent: components["schemas"]["ErrorItem"][];
            slow_24h: components["schemas"]["SlowSummary"];
            /**
             * Groups
             * @default []
             */
            groups: components["schemas"]["ErrorGroup"][];
            /**
             * Slowest
             * @default []
             */
            slowest: components["schemas"]["SlowItem"][];
        };
        /** EventDetail */
        EventDetail: {
            /** Event Id */
            event_id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** Category Id */
            category_id: number | null;
            /** Category Emoji */
            category_emoji: string | null;
            /** Category Title */
            category_title: string | null;
            /** Default Start Time */
            default_start_time: string | null;
            /** Default End Time */
            default_end_time: string | null;
            /**
             * Completion Mode
             * @enum {string}
             */
            completion_mode: "end_of_day" | "at_event_end" | "manual";
            /** Is Active */
            is_active: boolean;
        };
        /** EventGoalOption */
        EventGoalOption: {
            /** Event Id */
            event_id: number;
            /** Title */
            title: string;
            /** Max Count */
            max_count: number;
        };
        /** EventItem */
        EventItem: {
            /** Occurrence Id */
            occurrence_id: number;
            /** Event Id */
            event_id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** Start Date */
            start_date: string;
            /** Start Time */
            start_time: string | null;
            /** End Date */
            end_date: string | null;
            /** End Time */
            end_time: string | null;
            /** Is All Day */
            is_all_day: boolean;
            /** Category Id */
            category_id: number | null;
            /** Category Emoji */
            category_emoji: string | null;
            /** Category Title */
            category_title: string | null;
            /** Category Slug */
            category_slug: string | null;
            /** Is Today */
            is_today: boolean;
            /** Is Past */
            is_past: boolean;
            /** Birth Year */
            birth_year: number | null;
            /** Person Age */
            person_age: number | null;
            /**
             * Is Jubilee
             * @default false
             */
            is_jubilee: boolean;
            /**
             * Is Completed
             * @default false
             */
            is_completed: boolean;
            /**
             * Completion Mode
             * @default end_of_day
             */
            completion_mode: string;
        };
        /**
         * EventRecurrenceOut
         * @description Повторение в терминах формы; всё None — событие не повторяется.
         */
        EventRecurrenceOut: {
            /** Freq */
            freq: ("yearly" | "monthly" | "weekly" | "interval" | "daily") | null;
            /** Start Date Rule */
            start_date_rule: string | null;
            /** Until Date */
            until_date: string | null;
            /** Rec Weekdays */
            rec_weekdays: string | null;
            /** Rec Day */
            rec_day: number | null;
            /** Rec Month */
            rec_month: number | null;
            /** Rec Day Yearly */
            rec_day_yearly: number | null;
            /** Rec Interval */
            rec_interval: number | null;
        };
        /** EventReminderItem */
        EventReminderItem: {
            /** Id */
            id: number;
            /** Channel */
            channel: string;
            /** Mode */
            mode: string;
            /** Offset Minutes */
            offset_minutes: number | null;
            /** Fixed Time */
            fixed_time: string | null;
            /** Is Enabled */
            is_enabled: boolean;
        };
        /** EventSeriesPointOut */
        EventSeriesPointOut: {
            /** Label */
            label: string;
            /**
             * Start
             * Format: date
             */
            start: string;
            /**
             * End
             * Format: date
             */
            end: string;
            /** Count */
            count: number;
            /** Future */
            future: boolean;
        };
        /** EventStatsOut */
        EventStatsOut: {
            period: components["schemas"]["StatsPeriodOut"];
            /** Insights */
            insights: components["schemas"]["InsightOut"][];
            totals: components["schemas"]["EventTotalsOut"];
            /** Series */
            series: components["schemas"]["EventSeriesPointOut"][];
            /** Calendar */
            calendar: components["schemas"]["DayValueOut"][];
            /** Weekdays */
            weekdays: components["schemas"]["WeekdayCountOut"][];
            /** Categories */
            categories: components["schemas"]["CountItemOut"][];
            /** Upcoming */
            upcoming: components["schemas"]["StatsEventItemOut"][];
            /** Birthdays */
            birthdays: components["schemas"]["StatsEventItemOut"][];
        };
        /**
         * EventTemplateItem
         * @description Строка на странице «Шаблоны событий».
         */
        EventTemplateItem: {
            /** Event Id */
            event_id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** Category Id */
            category_id: number | null;
            /** Category Emoji */
            category_emoji: string | null;
            /** Category Title */
            category_title: string | null;
            /** Freq */
            freq: string | null;
            /** By Weekday */
            by_weekday: string | null;
            /** Freq Label */
            freq_label: string;
            /** Is Archived */
            is_archived: boolean;
            /** Next Date */
            next_date: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Completion Mode
             * @enum {string}
             */
            completion_mode: "end_of_day" | "at_event_end" | "manual";
            /** Default Start Time */
            default_start_time: string | null;
            /** Default End Time */
            default_end_time: string | null;
        };
        /** EventTotalsOut */
        EventTotalsOut: {
            /** Total */
            total: number;
            /** Past */
            past: number;
            /** Upcoming */
            upcoming: number;
            /** Completed */
            completed: number;
            /** Cancelled */
            cancelled: number;
            /** Compared */
            compared: number;
            /** Prev Compared */
            prev_compared: number;
            /** Free Days */
            free_days: number;
        };
        /** ExpiringDoc */
        ExpiringDoc: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Doc Type */
            doc_type: string | null;
            /** Expiry Date */
            expiry_date: string;
            /** Days Left */
            days_left: number;
        };
        /** ExpiringSub */
        ExpiringSub: {
            /** Subscription Id */
            subscription_id: number;
            /** Member Id */
            member_id: number | null;
            /** Contact Name */
            contact_name: string;
            /** Subscription Title */
            subscription_title: string;
            /** Paid Until */
            paid_until: string;
            /** Days Left */
            days_left: number;
        };
        /** FeedEvent */
        FeedEvent: {
            /** Icon */
            icon: string;
            /** Title */
            title: string;
            /** Subtitle */
            subtitle: string;
            /** Occurred At */
            occurred_at: string;
            /** Time Str */
            time_str: string;
            /** Amount Label */
            amount_label: string | null;
            /** Amount Css */
            amount_css: string | null;
        };
        /** FeedGroup */
        FeedGroup: {
            /** Label */
            label: string;
            /** Date */
            date: string;
            /** Events */
            events: components["schemas"]["FeedEvent"][];
        };
        /** FinCategoryItemFull */
        FinCategoryItemFull: {
            /** Category Id */
            category_id: number;
            /** Title */
            title: string;
            /** Category Type */
            category_type: string;
            /** Parent Id */
            parent_id: number | null;
            /**
             * Is Frequent
             * @default false
             */
            is_frequent: boolean;
            /**
             * Is Archived
             * @default false
             */
            is_archived: boolean;
            /**
             * Is System
             * @default false
             */
            is_system: boolean;
            /**
             * Is Mandatory
             * @default false
             */
            is_mandatory: boolean;
            /**
             * Is Regular
             * @default false
             */
            is_regular: boolean;
            /** Color */
            color: string | null;
            /** Emoji */
            emoji: string | null;
            /** Half Default */
            half_default: ("FIRST" | "SECOND" | "EQUAL") | null;
        };
        /** FinStateBlock */
        FinStateBlock: {
            /** Regular Total */
            regular_total: number;
            /** Credit Total */
            credit_total: number;
            /**
             * Credit Debt
             * @default 0
             */
            credit_debt: number;
            /**
             * Credit Overpay
             * @default 0
             */
            credit_overpay: number;
            /** Savings Total */
            savings_total: number;
            /** Collection Total */
            collection_total: number;
            /**
             * Collection Value
             * @default 0
             */
            collection_value: number;
            /** Collection Cost */
            collection_cost: number;
            /**
             * Assets Total
             * @default 0
             */
            assets_total: number;
            /**
             * Liabilities Total
             * @default 0
             */
            liabilities_total: number;
            /** Financial Result */
            financial_result: number;
            /** Debt Load Pct */
            debt_load_pct: number | null;
            /** Capital Delta 30 */
            capital_delta_30: number | null;
        };
        /** FinancialCurrencyBlock */
        FinancialCurrencyBlock: {
            /** Income */
            income: number;
            /** Expense */
            expense: number;
            /** Difference */
            difference: number;
        };
        /** GoalItem */
        GoalItem: {
            /** Goal Id */
            goal_id: number;
            /** Title */
            title: string;
            /** Currency */
            currency: string;
            /** Target Amount */
            target_amount: string | null;
            /** Current Balance */
            current_balance: string;
            /** Percent */
            percent: number | null;
            /** Wallet Count */
            wallet_count: number;
            /** Wallets */
            wallets: components["schemas"]["GoalWalletItem"][];
            /** Is System */
            is_system: boolean;
            /** Is Archived */
            is_archived: boolean;
        };
        /**
         * GoalMonthBreakdown
         * @description Из чего складывается клетка «Отложить» за месяц.
         */
        GoalMonthBreakdown: {
            /** Goal Id */
            goal_id: number;
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Manual */
            manual: string | null;
            /** Note */
            note: string;
            /** Computed Total */
            computed_total: string;
            /** Plans */
            plans: components["schemas"]["PlanShare"][];
            /** Effective */
            effective: string;
        };
        /** GoalPlanLine */
        GoalPlanLine: {
            /** Goal Id */
            goal_id: number;
            /** Plan Amount */
            plan_amount: string;
            /** Note */
            note?: string | null;
        };
        /** GoalWalletItem */
        GoalWalletItem: {
            /** Wallet Id */
            wallet_id: number;
            /** Title */
            title: string;
            /** Amount */
            amount: string;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail: components["schemas"]["ValidationError"][];
        };
        /** HabitDayOut */
        HabitDayOut: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Value */
            value: number;
            /** Due */
            due: number;
            /** Rate */
            rate: number | null;
        };
        /** HabitItem */
        HabitItem: {
            /** Habit Id */
            habit_id: number;
            /** Title */
            title: string;
            /** Note */
            note: string | null;
            /** Level */
            level: number;
            /** Level Label */
            level_label: string;
            /** Category Id */
            category_id: number | null;
            /** Category Emoji */
            category_emoji: string | null;
            /** Category Title */
            category_title: string | null;
            /** Current Streak */
            current_streak: number;
            /** Best Streak */
            best_streak: number;
            /** Done Count 30D */
            done_count_30d: number;
            /** Reminder Time */
            reminder_time: string | null;
            /** Done Today */
            done_today: boolean;
            /** Scheduled Today */
            scheduled_today: boolean;
            /** Recent Days */
            recent_days: boolean[];
            /** Is Archived */
            is_archived: boolean;
            /** Habit Type */
            habit_type: string;
            /** Target Count */
            target_count: number | null;
            /** Unit Label */
            unit_label: string | null;
            /** Today Count */
            today_count: number;
        };
        /** HabitRowOut */
        HabitRowOut: {
            /** Habit Id */
            habit_id: number;
            /** Title */
            title: string;
            /** Emoji */
            emoji: string | null;
            /** Done */
            done: number;
            /** Due */
            due: number;
            /** Skipped */
            skipped: number;
            /** Rate */
            rate: number | null;
            /** Prev Rate */
            prev_rate: number | null;
            /** Current Streak */
            current_streak: number;
            /** Best Streak */
            best_streak: number;
            /** Archived */
            archived: boolean;
        };
        /** HabitSeriesPointOut */
        HabitSeriesPointOut: {
            /** Label */
            label: string;
            /**
             * Start
             * Format: date
             */
            start: string;
            /**
             * End
             * Format: date
             */
            end: string;
            /** Rate */
            rate: number | null;
            /** Done */
            done: number | null;
        };
        /** HabitStatsOut */
        HabitStatsOut: {
            period: components["schemas"]["StatsPeriodOut"];
            /** Insights */
            insights: components["schemas"]["InsightOut"][];
            totals: components["schemas"]["HabitTotalsOut"];
            /** Habits */
            habits: components["schemas"]["HabitRowOut"][];
            /** Series */
            series: components["schemas"]["HabitSeriesPointOut"][];
            /** Calendar */
            calendar: components["schemas"]["HabitDayOut"][];
            /** Weekdays */
            weekdays: components["schemas"]["WeekdayRateOut"][];
        };
        /** HabitTotalsOut */
        HabitTotalsOut: {
            /** Rate */
            rate: number | null;
            /** Prev Rate */
            prev_rate: number | null;
            /** Done */
            done: number;
            /** Missed */
            missed: number;
            /** Skipped */
            skipped: number;
            /** Perfect Days */
            perfect_days: number;
            /** Habits */
            habits: number;
        };
        /** HistoryItem */
        HistoryItem: {
            /** Id */
            id: number;
            /** Created At */
            created_at: string;
            /** Status */
            status: string;
            /** Engine */
            engine: string;
            /** Source Text */
            source_text: string;
            /** Proposed Count */
            proposed_count: number;
            /** Saved Count */
            saved_count: number;
        };
        /** HolidayInfo */
        HolidayInfo: {
            /** Name */
            name: string;
            /** Icon */
            icon: string;
            /** Theme */
            theme: string;
        };
        /** HourCountOut */
        HourCountOut: {
            /** Hour */
            hour: number;
            /** Count */
            count: number;
        };
        /** InsightOut */
        InsightOut: {
            /**
             * Tone
             * @enum {string}
             */
            tone: "good" | "bad" | "neutral";
            /** Text */
            text: string;
        };
        /** ItemCreate */
        ItemCreate: {
            /** Category Id */
            category_id: number;
            /** Name */
            name?: string | null;
            /** Serial Number */
            serial_number?: string | null;
            /** Denomination */
            denomination?: string | null;
            /** Country */
            country?: string | null;
            /** Issue Year */
            issue_year?: number | null;
            /** Series */
            series?: string | null;
            /** Pokemon Card Id */
            pokemon_card_id?: string | null;
            /** Pokemon Set Name */
            pokemon_set_name?: string | null;
            /** Pokemon Card Number */
            pokemon_card_number?: string | null;
            /** Pokemon Rarity */
            pokemon_rarity?: string | null;
            /** Pokemon Image Url */
            pokemon_image_url?: string | null;
            /** Acquisition Date */
            acquisition_date?: string | null;
            /**
             * Acquisition Price
             * @default 0
             */
            acquisition_price: number;
            /**
             * Current Value
             * @default 0
             */
            current_value: number;
            /** Comment */
            comment?: string | null;
            /**
             * Sort Order
             * @default 0
             */
            sort_order: number;
        };
        /** ItemOut */
        ItemOut: {
            /** Id */
            id: number;
            /** Category Id */
            category_id: number;
            /** Name */
            name: string | null;
            /** Serial Number */
            serial_number: string | null;
            /** Denomination */
            denomination: string | null;
            /** Country */
            country: string | null;
            /** Issue Year */
            issue_year: number | null;
            /** Series */
            series: string | null;
            /** Pokemon Card Id */
            pokemon_card_id: string | null;
            /** Pokemon Set Name */
            pokemon_set_name: string | null;
            /** Pokemon Card Number */
            pokemon_card_number: string | null;
            /** Pokemon Rarity */
            pokemon_rarity: string | null;
            /** Pokemon Image Url */
            pokemon_image_url: string | null;
            /** Acquisition Date */
            acquisition_date: string | null;
            /** Acquisition Price */
            acquisition_price: number;
            /** Current Value */
            current_value: number;
            /** Roi Pct */
            roi_pct: number | null;
            /** Comment */
            comment: string | null;
            /** Sort Order */
            sort_order: number;
        };
        /** ItemUpdate */
        ItemUpdate: {
            /** Name */
            name?: string | null;
            /** Serial Number */
            serial_number?: string | null;
            /** Denomination */
            denomination?: string | null;
            /** Country */
            country?: string | null;
            /** Issue Year */
            issue_year?: number | null;
            /** Series */
            series?: string | null;
            /** Pokemon Card Id */
            pokemon_card_id?: string | null;
            /** Pokemon Set Name */
            pokemon_set_name?: string | null;
            /** Pokemon Card Number */
            pokemon_card_number?: string | null;
            /** Pokemon Rarity */
            pokemon_rarity?: string | null;
            /** Pokemon Image Url */
            pokemon_image_url?: string | null;
            /** Acquisition Date */
            acquisition_date?: string | null;
            /** Acquisition Price */
            acquisition_price?: number | null;
            /** Current Value */
            current_value?: number | null;
            /** Comment */
            comment?: string | null;
            /** Sort Order */
            sort_order?: number | null;
        };
        /** KindPref */
        KindPref: {
            /** Code */
            code: string;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /**
             * Silent
             * @default false
             */
            silent: boolean;
        };
        /** KindsIn */
        KindsIn: {
            /** Kinds */
            kinds: components["schemas"]["KindPref"][];
        };
        /** KinopoiskConfigResponse */
        KinopoiskConfigResponse: {
            /** Has Key */
            has_key: boolean;
            /** Source */
            source: string;
            /** Masked */
            masked: string | null;
        };
        /** KpPremiereResult */
        KpPremiereResult: {
            /** Premiere Ru */
            premiere_ru: string | null;
            /** Premiere World */
            premiere_world: string | null;
        };
        /**
         * LevelBlock
         * @description XP-уровень. Карточки на дашборде нет, но на этом поле живёт
         *     поздравление с новым уровнем (LevelUpOverlay в layout).
         */
        LevelBlock: {
            /** Level */
            level: number;
            /** Total Xp */
            total_xp: number;
            /** Current Level Xp */
            current_level_xp: number;
            /** Xp To Next Level */
            xp_to_next_level: number;
            /** Percent Progress */
            percent_progress: number;
            /** Xp This Month */
            xp_this_month: number;
        };
        /**
         * ListCard
         * @description Строка на странице «Списки».
         */
        ListCard: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** List Type */
            list_type: string;
            /** Slug */
            slug: string;
            /** Is Public */
            is_public: boolean;
            /** Item Count */
            item_count: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /** ListGroupOut */
        ListGroupOut: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Sort Order */
            sort_order: number;
            /** Color */
            color: string | null;
        };
        /** ListItemOut */
        ListItemOut: {
            /** Id */
            id: number;
            /** List Id */
            list_id: number;
            /** Group Id */
            group_id: number | null;
            /** Title */
            title: string;
            /** Note */
            note: string | null;
            /** Url */
            url: string | null;
            /** Image Url */
            image_url: string | null;
            /** Price */
            price: string | null;
            /** Currency */
            currency: string;
            /** Want By */
            want_by: string | null;
            /** Task Id */
            task_id: number | null;
            /** Status */
            status: string;
            /** Reserved By */
            reserved_by: string | null;
            /** Planned Op Template Id */
            planned_op_template_id: number | null;
            /** Sort Order */
            sort_order: number;
            /** Completed At */
            completed_at: string | null;
            /** Created At */
            created_at: string | null;
        };
        /** ListPlanItemOut */
        ListPlanItemOut: {
            /** Id */
            id: number;
            /** List Id */
            list_id: number;
            /** Title */
            title: string;
            /** Amount */
            amount: string;
            /** Sort Order */
            sort_order: number;
            /** Created At */
            created_at: string | null;
        };
        /** ListStatusDef */
        ListStatusDef: {
            /** Key */
            key: string;
            /** Label */
            label: string;
            /** Color */
            color: string;
        };
        /**
         * ListSummaryOut
         * @description Сводка поездки: бюджет, план, факт, задачи.
         */
        ListSummaryOut: {
            /** Budget Amount */
            budget_amount: string | null;
            /** Plan Total */
            plan_total: string;
            /** Plan Items Count */
            plan_items_count: number;
            /** Effective Budget */
            effective_budget: string | null;
            /** Fact Amount */
            fact_amount: string;
            /** Tasks Total */
            tasks_total: number;
            /** Tasks Done */
            tasks_done: number;
            /** Txn Count */
            txn_count: number;
            /** Period From */
            period_from: string | null;
            /** Period To */
            period_to: string | null;
        };
        /** LookupResult */
        LookupResult: {
            /** Title */
            title: string;
            /** Author */
            author: string | null;
            /** Cover Url */
            cover_url: string | null;
            /** Kp Id */
            kp_id: number | null;
            /** Year */
            year: number | null;
        };
        /** MaintenanceCreate */
        MaintenanceCreate: {
            /** Title */
            title: string;
            /** Description */
            description?: string | null;
            /** Interval Days */
            interval_days: number;
            /** Last Done Date */
            last_done_date?: string | null;
            /**
             * Notify Days Before
             * @default 3
             */
            notify_days_before: number | null;
        };
        /** MaintenanceOut */
        MaintenanceOut: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** Interval Days */
            interval_days: number;
            /** Last Done Date */
            last_done_date: string | null;
            /** Last Done Note */
            last_done_note: string | null;
            /** Notify Days Before */
            notify_days_before: number | null;
            /** Is Archived */
            is_archived: boolean;
            /** Next Due Date */
            next_due_date: string | null;
            /** Days Until Next */
            days_until_next: number | null;
            /** Is Overdue */
            is_overdue: boolean;
            /** Is Never Done */
            is_never_done: boolean;
        };
        /** MaintenanceUpdate */
        MaintenanceUpdate: {
            /** Title */
            title?: string | null;
            /** Description */
            description?: string | null;
            /** Interval Days */
            interval_days?: number | null;
            /** Last Done Date */
            last_done_date?: string | null;
            /** Notify Days Before */
            notify_days_before?: number | null;
        };
        /** MarkDoneBody */
        MarkDoneBody: {
            /** Done Date */
            done_date?: string | null;
            /** Note */
            note?: string | null;
        };
        /**
         * MatrixCategoryCell
         * @description Ячейка строки статьи: у неё всегда полный набор полей.
         */
        MatrixCategoryCell: {
            /** Plan */
            plan: number;
            /** Fact */
            fact: number;
            /** Deviation */
            deviation: number;
            /**
             * Plan Manual
             * @description Вписано руками.
             */
            plan_manual: number;
            /**
             * Plan Planned
             * @description Из плановых операций.
             */
            plan_planned: number;
            /**
             * Note
             * @description Заметка к плану, пустая строка — нет заметки.
             */
            note: string;
            /**
             * Plan Unknown
             * @description Есть плановая операция без суммы — точка вместо «—». У группы поднимается с любой подстатьи.
             */
            plan_unknown: boolean;
            /**
             * Is Computed
             * @description План взят из накопительного плана цели (трата из накоплений), а не вписан руками.
             */
            is_computed: boolean;
            /**
             * Plan Part1
             * @description Бюджет по половинам: сумма 1-й части от плана клетки, null — статья не разбита. Только у статьи при шаге «месяц»; у группы null — её части сайт складывает из подстатей. Без ручной разбивки — по настройке статьи.
             */
            plan_part1: number | null;
            /**
             * Plan Part1 Auto
             * @description plan_part1 посчитан по настройке статьи (часть месяца по умолчанию), а не раскидан руками.
             * @default false
             */
            plan_part1_auto: boolean;
        };
        /** MatrixCategoryRow */
        MatrixCategoryRow: {
            /** Category Id */
            category_id: number;
            /** Title */
            title: string;
            /** Is System */
            is_system: boolean;
            /** Is Credit */
            is_credit: boolean;
            /**
             * Kind
             * @enum {string}
             */
            kind: "INCOME" | "EXPENSE";
            /** Parent Id */
            parent_id: number | null;
            /**
             * Half Default
             * @description Бюджет по половинам: своя настройка статьи — куда идёт план, если месяц не раскидан руками.
             */
            half_default: ("FIRST" | "SECOND" | "EQUAL") | null;
            /**
             * Half Default Effective
             * @description Действующая настройка: своя или унаследованная от группы.
             */
            half_default_effective: ("FIRST" | "SECOND" | "EQUAL") | null;
            /** Depth */
            depth: number;
            /**
             * Is Group
             * @default false
             */
            is_group: boolean;
            /**
             * Is Child
             * @default false
             */
            is_child: boolean;
            /** Cells */
            cells: components["schemas"]["MatrixCategoryCell"][];
            total: components["schemas"]["MatrixCell"];
            /**
             * Avg Fact
             * @description Средний месячный факт за avg_months закрытых месяцев.
             */
            avg_fact: number;
            /**
             * Avg Months Used
             * @description В скольких из этих месяцев факт вообще был — иначе редкая статья молча выглядела бы дешевле, чем она есть.
             */
            avg_months_used: number;
        };
        /** MatrixCell */
        MatrixCell: {
            /** Plan */
            plan: number;
            /** Fact */
            fact: number;
            /** Deviation */
            deviation: number;
            /**
             * Plan Manual
             * @description Вписано руками. Нет у целей и долгов.
             */
            plan_manual: number | null;
            /**
             * Plan Planned
             * @description Из плановых операций. Нет у целей и долгов.
             */
            plan_planned: number | null;
            /**
             * Note
             * @description Заметка к плану (статьи и снятия).
             */
            note: string | null;
            /**
             * Plan Unknown
             * @description Есть плановая операция без суммы — сайт рисует точку вместо «—».
             */
            plan_unknown: boolean | null;
            /**
             * Is Computed
             * @description План посчитан накопительным планом цели, а не вписан руками — показывается иначе, иначе непонятно, откуда сумма, которую не вводили.
             */
            is_computed: boolean | null;
            /**
             * Plan Rest
             * @description Только «Прочие»: остаток, посчитанный по каждой статье отдельно (сумма положительных). Простое план − факт тут врёт: факт одной статьи гасил бы план другой.
             */
            plan_rest: number | null;
            /**
             * Fact Prepaid
             * @description Цели: сколько из факта переведено заранее, до начала месяца (операции с выбранным «месяцем бюджета»).
             */
            fact_prepaid: number | null;
        };
        /** MatrixDebtRow */
        MatrixDebtRow: {
            /** Debt Id */
            debt_id: number;
            /** Title */
            title: string;
            /** Due Date */
            due_date: string | null;
            /** Is Closed */
            is_closed: boolean;
            /** Cells */
            cells: components["schemas"]["MatrixCell"][];
            total: components["schemas"]["MatrixCell"];
        };
        /** MatrixDebtSection */
        MatrixDebtSection: {
            /** Rows */
            rows: components["schemas"]["MatrixDebtRow"][];
            /** Cells */
            cells: components["schemas"]["MatrixCell"][];
            total: components["schemas"]["MatrixCell"];
        };
        /** MatrixGoalRow */
        MatrixGoalRow: {
            /** Goal Id */
            goal_id: number;
            /** Title */
            title: string;
            /** Currency */
            currency: string | null;
            /** Cells */
            cells: components["schemas"]["MatrixCell"][];
            total: components["schemas"]["MatrixCell"];
            /** Avg Fact */
            avg_fact: number | null;
            /** Avg Months Used */
            avg_months_used: number | null;
        };
        /** MatrixPeriod */
        MatrixPeriod: {
            /** Index */
            index: number;
            /** Label */
            label: string;
            /** Short Label */
            short_label: string;
            /** Range Start */
            range_start: string;
            /** Range End */
            range_end: string;
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Has Manual Plan */
            has_manual_plan: boolean;
            /**
             * Has Fact
             * @description В периоде есть хоть какой-то факт. У будущих месяцев это значит, что деньги внесены заранее; колонки П/Ф/Ост фронт раскрывает только у следующего месяца, дальше — один план.
             */
            has_fact: boolean;
        };
        /** MatrixResult */
        MatrixResult: {
            /** Cells */
            cells: components["schemas"]["MatrixResultCell"][];
            total: components["schemas"]["MatrixResultCell"];
        };
        /** MatrixResultCell */
        MatrixResultCell: {
            /** Plan */
            plan: number;
            /** Fact */
            fact: number;
        };
        /** MatrixSection */
        MatrixSection: {
            /** Cells */
            cells: components["schemas"]["MatrixCell"][];
            total: components["schemas"]["MatrixCell"];
            /** Avg Total */
            avg_total: number | null;
        };
        /** MediaCreate */
        MediaCreate: {
            /** Media Type */
            media_type: string;
            /** Title */
            title: string;
            /** Author */
            author?: string | null;
            /**
             * Status
             * @default want
             */
            status: string;
            /** Rating */
            rating?: number | null;
            /** Cover Url */
            cover_url?: string | null;
            /** Note */
            note?: string | null;
            /** Finished At */
            finished_at?: string | null;
            /** Release Date */
            release_date?: string | null;
            /** Release Date Source */
            release_date_source?: string | null;
            /** Kp Id */
            kp_id?: number | null;
            /** Next Episode Date */
            next_episode_date?: string | null;
            /** Next Episode Label */
            next_episode_label?: string | null;
            /** Episodes Total */
            episodes_total?: number | null;
            /** Episodes Every */
            episodes_every?: string | null;
        };
        /** MediaEntryOut */
        MediaEntryOut: {
            /** Id */
            id: number;
            /** Media Type */
            media_type: string;
            /** Title */
            title: string;
            /** Author */
            author: string | null;
            /** Status */
            status: string;
            /** Rating */
            rating: number | null;
            /** Cover Url */
            cover_url: string | null;
            /** Note */
            note: string | null;
            /** Finished At */
            finished_at: string | null;
            /** Release Date */
            release_date: string | null;
            /** Release Date Source */
            release_date_source: string | null;
            /** Kp Id */
            kp_id: number | null;
            /** Episodes Count */
            episodes_count: number | null;
            /** Next Episode Date */
            next_episode_date: string | null;
            /** Next Episode Label */
            next_episode_label: string | null;
            /** Event Id */
            event_id: number | null;
            /** Episodes Total */
            episodes_total: number | null;
            /** Episodes Every */
            episodes_every: string | null;
            /** Episodes Watched */
            episodes_watched: number | null;
            /** Last Episode Date */
            last_episode_date: string | null;
        };
        /** MediaUpdate */
        MediaUpdate: {
            /** Status */
            status?: string | null;
            /** Rating */
            rating?: number | null;
            /** Note */
            note?: string | null;
            /** Finished At */
            finished_at?: string | null;
            /** Cover Url */
            cover_url?: string | null;
            /** Title */
            title?: string | null;
            /** Author */
            author?: string | null;
            /** Release Date */
            release_date?: string | null;
            /** Release Date Source */
            release_date_source?: string | null;
            /** Kp Id */
            kp_id?: number | null;
            /** Next Episode Date */
            next_episode_date?: string | null;
            /** Next Episode Label */
            next_episode_label?: string | null;
            /** Episodes Total */
            episodes_total?: number | null;
            /** Episodes Every */
            episodes_every?: string | null;
        };
        /** MemberItem */
        MemberItem: {
            /** Member Id */
            member_id: number;
            /** Contact Id */
            contact_id: number;
            /** Contact Name */
            contact_name: string;
            /** Paid Until */
            paid_until: string | null;
            /** Days Left */
            days_left: number | null;
            /** Payment Per Month */
            payment_per_month: number | null;
        };
        /** MoneyBehaviourOut */
        MoneyBehaviourOut: {
            /** Per Day */
            per_day: number;
            /** Prev Per Day */
            prev_per_day: number;
            /** No Spend Days */
            no_spend_days: number;
            /** Prev No Spend Days */
            prev_no_spend_days: number;
            /** Ops Count */
            ops_count: number;
            /** Prev Ops Count */
            prev_ops_count: number;
            /** Avg Op */
            avg_op: number | null;
            /** Prev Avg Op */
            prev_avg_op: number | null;
            /** Median Op */
            median_op: number | null;
            /** Prev Median Op */
            prev_median_op: number | null;
            max_day: components["schemas"]["MoneyMaxDayOut"] | null;
        };
        /**
         * MoneyBreakdownLinkOut
         * @description Те же фильтры для раздела «Операции».
         */
        MoneyBreakdownLinkOut: {
            /** Operation Type */
            operation_type: string | null;
            /** Category Id */
            category_id: number | null;
            /** Wallet Id */
            wallet_id: number | null;
            /** Date From */
            date_from: string | null;
            /** Date To */
            date_to: string | null;
            /**
             * Budget Dates
             * @default false
             */
            budget_dates: boolean;
        };
        /** MoneyBreakdownOut */
        MoneyBreakdownOut: {
            /** Title */
            title: string;
            /** Subtitle */
            subtitle: string;
            /** Total */
            total: number | null;
            /** Count */
            count: number;
            /** Truncated */
            truncated: boolean;
            /** Rows */
            rows: components["schemas"]["MoneyBreakdownRowOut"][];
            link: components["schemas"]["MoneyBreakdownLinkOut"] | null;
        };
        /** MoneyBreakdownRowOut */
        MoneyBreakdownRowOut: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "operation" | "wallet" | "item" | "debt" | "payment" | "day" | "group";
            /** Id */
            id: number | null;
            /** Date */
            date: string | null;
            /** Title */
            title: string;
            /** Subtitle */
            subtitle: string | null;
            /** Amount */
            amount: number | null;
            /** Operation Type */
            operation_type: string | null;
        };
        /** MoneyCalendarDayOut */
        MoneyCalendarDayOut: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Value */
            value: number | null;
            /** Future */
            future: boolean;
        };
        /** MoneyCalendarSummaryOut */
        MoneyCalendarSummaryOut: {
            /** No Spend Days */
            no_spend_days: number;
            /** Spend Days */
            spend_days: number;
            max_day: components["schemas"]["MoneyMaxDayOut"] | null;
            /** Avg */
            avg: number | null;
            /** Above Avg */
            above_avg: number;
            /** Below Avg */
            below_avg: number;
            /** Total */
            total: number;
        };
        /** MoneyCapitalOut */
        MoneyCapitalOut: {
            /** Start */
            start: number | null;
            /** End */
            end: number | null;
            /** Change */
            change: number | null;
            /** Points */
            points: components["schemas"]["DayValueOut"][];
        };
        /** MoneyCategoryOut */
        MoneyCategoryOut: {
            /** Id */
            id: number | null;
            /** Title */
            title: string;
            /** Emoji */
            emoji: string | null;
            /** Color */
            color: string | null;
            /** Amount */
            amount: number;
            /** Share */
            share: number;
            /** Prev Amount */
            prev_amount: number;
            /** Change */
            change: number;
            /** Change Pct */
            change_pct: number | null;
            /**
             * Children
             * @default []
             */
            children: components["schemas"]["MoneySubcategoryOut"][];
        };
        /** MoneyCreditOut */
        MoneyCreditOut: {
            /** Start */
            start: number | null;
            /** End */
            end: number;
            /** Change */
            change: number | null;
            /** Change Pct */
            change_pct: number | null;
            /** Wallets */
            wallets: components["schemas"]["MoneyCreditWalletOut"][];
            /** Points */
            points: components["schemas"]["MoneyCreditPointOut"][];
        };
        /** MoneyCreditPointOut */
        MoneyCreditPointOut: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Total */
            total: number;
            /** Values */
            values: number[];
        };
        /** MoneyCreditWalletOut */
        MoneyCreditWalletOut: {
            /** Wallet Id */
            wallet_id: number;
            /** Title */
            title: string;
            /** Is Archived */
            is_archived: boolean;
            /** Start */
            start: number | null;
            /** End */
            end: number;
        };
        /** MoneyCumulativeOut */
        MoneyCumulativeOut: {
            /** Current */
            current: number[];
            /** Previous */
            previous: number[];
            /** Average */
            average: number[] | null;
            /** Budget */
            budget: (number | null)[] | null;
            /**
             * Budget Months
             * @default 0
             */
            budget_months: number;
            /**
             * Budget Months Total
             * @default 0
             */
            budget_months_total: number;
            /** Budget Total */
            budget_total: number | null;
        };
        /** MoneyDriverOut */
        MoneyDriverOut: {
            /** Id */
            id: number | null;
            /** Title */
            title: string;
            /** Emoji */
            emoji: string | null;
            /** Color */
            color: string | null;
            /** Change */
            change: number;
            /** Change Pct */
            change_pct: number | null;
        };
        /** MoneyDriversOut */
        MoneyDriversOut: {
            /** Up */
            up: components["schemas"]["MoneyDriverOut"][];
            /** Down */
            down: components["schemas"]["MoneyDriverOut"][];
        };
        /** MoneyForecastOut */
        MoneyForecastOut: {
            /** Expense */
            expense: number;
            /** Vs Avg Pct */
            vs_avg_pct: number | null;
            /** Vs Budget Pct */
            vs_budget_pct: number | null;
        };
        /** MoneyIncomeSummaryOut */
        MoneyIncomeSummaryOut: {
            /** Sources */
            sources: number;
            /** Top Id */
            top_id: number | null;
            /** Top Title */
            top_title: string | null;
            /** Top Share */
            top_share: number | null;
            /** Without Top */
            without_top: number | null;
        };
        /** MoneyMandatoryOut */
        MoneyMandatoryOut: {
            /** Amount */
            amount: number;
            /** Share */
            share: number | null;
            /** Share Of Income */
            share_of_income: number | null;
            /** Prev Share */
            prev_share: number | null;
            /**
             * Other Amount
             * @default 0
             */
            other_amount: number;
        };
        /** MoneyMaxDayOut */
        MoneyMaxDayOut: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Amount */
            amount: number;
            /** Share */
            share: number;
        };
        /** MoneyRegularCategoryOut */
        MoneyRegularCategoryOut: {
            /** Id */
            id: number | null;
            /** Title */
            title: string;
            /** Emoji */
            emoji: string | null;
            /** Color */
            color: string | null;
            /** Plan */
            plan: number | null;
            /** Fact */
            fact: number;
            /** Share */
            share: number | null;
        };
        /** MoneyRegularCountsOut */
        MoneyRegularCountsOut: {
            /** Done */
            done: number;
            /** Done Without Op */
            done_without_op: number;
            /** Pending */
            pending: number;
            /** Overdue */
            overdue: number;
            /** Skipped */
            skipped: number;
        };
        /** MoneyRegularOut */
        MoneyRegularOut: {
            /** Configured */
            configured: boolean;
            /** Plan */
            plan: number | null;
            /** Fact */
            fact: number;
            /** Share */
            share: number | null;
            /** Prev Fact */
            prev_fact: number;
            /** Change */
            change: number;
            /** Change Pct */
            change_pct: number | null;
            counts: components["schemas"]["MoneyRegularCountsOut"];
            /** Overdue Amount */
            overdue_amount: number;
            /** Categories */
            categories: components["schemas"]["MoneyRegularCategoryOut"][];
            /** Points */
            points: components["schemas"]["MoneyRegularPointOut"][];
            /** Credit Repayment */
            credit_repayment: number;
            /** Prev Credit Repayment */
            prev_credit_repayment: number;
        };
        /** MoneyRegularPointOut */
        MoneyRegularPointOut: {
            /** Label */
            label: string;
            /**
             * Start
             * Format: date
             */
            start: string;
            /**
             * End
             * Format: date
             */
            end: string;
            /** Value */
            value: number | null;
        };
        /** MoneySavingsOut */
        MoneySavingsOut: {
            /** Amount */
            amount: number;
            /** Rate */
            rate: number | null;
            /** Prev Amount */
            prev_amount: number;
            /** Prev Rate */
            prev_rate: number | null;
            /** Change */
            change: number;
            /** Spent Share */
            spent_share: number | null;
            /** Is Deficit */
            is_deficit: boolean;
            /** Points */
            points: components["schemas"]["MoneySavingsPointOut"][];
        };
        /** MoneySavingsPointOut */
        MoneySavingsPointOut: {
            /** Label */
            label: string;
            /**
             * Start
             * Format: date
             */
            start: string;
            /**
             * End
             * Format: date
             */
            end: string;
            /** Rate */
            rate: number | null;
        };
        /** MoneySeriesPointOut */
        MoneySeriesPointOut: {
            /** Label */
            label: string;
            /**
             * Start
             * Format: date
             */
            start: string;
            /**
             * End
             * Format: date
             */
            end: string;
            /** Income */
            income: number | null;
            /** Expense */
            expense: number | null;
            /** Net */
            net: number | null;
        };
        /** MoneySeriesSummaryOut */
        MoneySeriesSummaryOut: {
            /** Surplus */
            surplus: number;
            /** Deficit */
            deficit: number;
            /** Zero */
            zero: number;
        };
        /** MoneyStatsOut */
        MoneyStatsOut: {
            period: components["schemas"]["StatsPeriodOut"];
            /** Insights */
            insights: components["schemas"]["InsightOut"][];
            /** Accounting Start */
            accounting_start: string | null;
            totals: components["schemas"]["MoneyTotalsOut"];
            forecast: components["schemas"]["MoneyForecastOut"] | null;
            /** Series */
            series: components["schemas"]["MoneySeriesPointOut"][];
            series_summary: components["schemas"]["MoneySeriesSummaryOut"];
            cumulative: components["schemas"]["MoneyCumulativeOut"];
            /** Budget Fact */
            budget_fact: number | null;
            /** Budget Plan To Date */
            budget_plan_to_date: number | null;
            savings: components["schemas"]["MoneySavingsOut"];
            capital: components["schemas"]["MoneyCapitalOut"];
            credit: components["schemas"]["MoneyCreditOut"] | null;
            structure: components["schemas"]["MoneyStructureOut"] | null;
            /** Calendar */
            calendar: components["schemas"]["MoneyCalendarDayOut"][];
            calendar_summary: components["schemas"]["MoneyCalendarSummaryOut"];
            /** Categories */
            categories: components["schemas"]["MoneyCategoryOut"][];
            expense_drivers: components["schemas"]["MoneyDriversOut"];
            /** Income Sources */
            income_sources: components["schemas"]["MoneyCategoryOut"][];
            income_drivers: components["schemas"]["MoneyDriversOut"];
            income_summary: components["schemas"]["MoneyIncomeSummaryOut"];
            mandatory: components["schemas"]["MoneyMandatoryOut"] | null;
            /** Weekdays */
            weekdays: components["schemas"]["MoneyWeekdayOut"][];
            behaviour: components["schemas"]["MoneyBehaviourOut"];
            regular: components["schemas"]["MoneyRegularOut"];
            /** Top Expenses */
            top_expenses: components["schemas"]["MoneyTopExpenseOut"][];
            top_summary: components["schemas"]["MoneyTopSummaryOut"];
        };
        /** MoneyStructureItemOut */
        MoneyStructureItemOut: {
            /**
             * Key
             * @enum {string}
             */
            key: "regular" | "savings" | "collection" | "lent" | "credit_overpay" | "credit" | "borrowed";
            /** Title */
            title: string;
            /** Amount */
            amount: number;
            /** Share */
            share: number | null;
        };
        /** MoneyStructureOut */
        MoneyStructureOut: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Assets Total */
            assets_total: number;
            /** Liabilities Total */
            liabilities_total: number;
            /** Net */
            net: number;
            /** Assets */
            assets: components["schemas"]["MoneyStructureItemOut"][];
            /** Liabilities */
            liabilities: components["schemas"]["MoneyStructureItemOut"][];
        };
        /** MoneySubcategoryOut */
        MoneySubcategoryOut: {
            /** Id */
            id: number | null;
            /** Title */
            title: string;
            /** Emoji */
            emoji: string | null;
            /** Color */
            color: string | null;
            /** Own */
            own: boolean;
            /** Amount */
            amount: number;
            /** Share */
            share: number;
            /** Prev Amount */
            prev_amount: number;
            /** Change */
            change: number;
            /** Change Pct */
            change_pct: number | null;
        };
        /** MoneyTopExpenseOut */
        MoneyTopExpenseOut: {
            /** Transaction Id */
            transaction_id: number;
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Amount */
            amount: number;
            /** Share */
            share: number | null;
            /** Description */
            description: string;
            /** Category */
            category: string;
            /** Emoji */
            emoji: string | null;
        };
        /** MoneyTopSummaryOut */
        MoneyTopSummaryOut: {
            /** Total */
            total: number;
            /** Share */
            share: number | null;
            /** Rest Total */
            rest_total: number;
            /** Rest Per Day */
            rest_per_day: number;
        };
        /** MoneyTotalsOut */
        MoneyTotalsOut: {
            /** Income */
            income: number;
            /** Expense */
            expense: number;
            /** Net */
            net: number;
            /** Savings Rate */
            savings_rate: number | null;
            /** Prev Income */
            prev_income: number;
            /** Prev Expense */
            prev_expense: number;
            /** Prev Net */
            prev_net: number;
            /** Prev Savings Rate */
            prev_savings_rate: number | null;
            /** Avg Income */
            avg_income: number | null;
            /** Avg Expense */
            avg_expense: number | null;
            /** Avg Periods */
            avg_periods: number;
            /** Per Day Expense */
            per_day_expense: number;
            /** No Spend Days */
            no_spend_days: number;
        };
        /** MoneyWeekdayOut */
        MoneyWeekdayOut: {
            /** Day */
            day: string;
            /** Total */
            total: number;
            /** Avg */
            avg: number;
        };
        /** MonthBudgetOut */
        MonthBudgetOut: {
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Period Label */
            period_label: string;
            income_total: components["schemas"]["PlanFact"];
            expense_total: components["schemas"]["PlanFact"];
            /** Income Rows */
            income_rows: components["schemas"]["MonthBudgetRow"][];
            /** Expense Rows */
            expense_rows: components["schemas"]["MonthBudgetRow"][];
            saving_total: components["schemas"]["PlanFact"];
            /** Saving Rows */
            saving_rows: components["schemas"]["MonthGoalRow"][];
            withdrawal_total: components["schemas"]["PlanFact"];
            /** Withdrawal Rows */
            withdrawal_rows: components["schemas"]["MonthGoalRow"][];
        };
        /** MonthBudgetRow */
        MonthBudgetRow: {
            /** Category Id */
            category_id: number | null;
            /** Title */
            title: string;
            /** Depth */
            depth: number;
            /** Parent Id */
            parent_id: number | null;
            /** Plan */
            plan: number;
            /** Fact */
            fact: number;
        };
        /** MonthGoalRow */
        MonthGoalRow: {
            /** Goal Id */
            goal_id: number;
            /** Title */
            title: string;
            /** Plan */
            plan: number;
            /** Fact */
            fact: number;
            /** Is Computed */
            is_computed: boolean;
        };
        /** MonthlyXpOut */
        MonthlyXpOut: {
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Month Name */
            month_name: string;
            /** Xp */
            xp: number;
        };
        /** MovePresetRequest */
        MovePresetRequest: {
            /** Direction */
            direction: string;
        };
        /** NotificationItem */
        NotificationItem: {
            /** Id */
            id: number;
            /** Rule Code */
            rule_code: string;
            /** Entity Type */
            entity_type: string | null;
            /** Entity Id */
            entity_id: number | null;
            /** Severity */
            severity: string;
            /** Title */
            title: string;
            /** Body Inapp */
            body_inapp: string;
            /** Is Read */
            is_read: boolean;
            /** Created At */
            created_at: string;
        };
        /** NotificationKindOut */
        NotificationKindOut: {
            /** Code */
            code: string;
            /** Title */
            title: string;
            /** Enabled */
            enabled: boolean;
            /** Silent */
            silent: boolean;
        };
        /** NotificationRuleOut */
        NotificationRuleOut: {
            /** Id */
            id: number;
            /** Code */
            code: string;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** Enabled */
            enabled: boolean;
        };
        /** NotifyHealthOut */
        NotifyHealthOut: {
            /** Healthy */
            healthy: boolean;
            /** Problem */
            problem: string | null;
            /** Hint */
            hint: string | null;
            /** Telegram Connected */
            telegram_connected: boolean;
            /** Channel Enabled */
            channel_enabled: boolean;
            /** Failures 24H */
            failures_24h: number;
            /** Last Error */
            last_error: string | null;
            /** Last Error At */
            last_error_at: string | null;
        };
        /** OkOut */
        OkOut: {
            /** Ok */
            ok: boolean;
        };
        /** OpenAIConfigResponse */
        OpenAIConfigResponse: {
            /** Has Key */
            has_key: boolean;
            /** Source */
            source: string;
            /** Masked */
            masked: string | null;
        };
        /** OtherBreakdownOut */
        OtherBreakdownOut: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "INCOME" | "EXPENSE";
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Rows */
            rows: components["schemas"]["OtherBreakdownRow"][];
        };
        /** OtherBreakdownRow */
        OtherBreakdownRow: {
            /** Category Id */
            category_id: number | null;
            /** Title */
            title: string;
            /** Plan */
            plan: number;
            /** Plan Manual */
            plan_manual: number;
            /** Plan Planned */
            plan_planned: number;
            /** Fact */
            fact: number;
            /** Is Hidden */
            is_hidden: boolean;
            /** Is Archived */
            is_archived: boolean;
            /** Is System */
            is_system: boolean;
        };
        /** OverdueTaskOut */
        OverdueTaskOut: {
            /** Task Id */
            task_id: number;
            /** Title */
            title: string;
            /**
             * Due Date
             * Format: date
             */
            due_date: string;
            /** Days */
            days: number;
        };
        /** ParseRequest */
        ParseRequest: {
            /** Text */
            text: string;
        };
        /** ParseResponse */
        ParseResponse: {
            /** Parse Id */
            parse_id: number | null;
            /** Engine */
            engine: string;
            /** Proposals */
            proposals: components["schemas"]["ProposalOut"][];
            /** Error */
            error: string | null;
        };
        /** PatchKinopoiskKeyRequest */
        PatchKinopoiskKeyRequest: {
            /** Api Key */
            api_key: string;
        };
        /** PatchOpenAIKeyRequest */
        PatchOpenAIKeyRequest: {
            /** Api Key */
            api_key: string;
        };
        /** PlanDayGroupOut */
        PlanDayGroupOut: {
            /** Date */
            date: string | null;
            /** Date Label */
            date_label: string;
            /** Is Today */
            is_today: boolean;
            /** Is Overdue Group */
            is_overdue_group: boolean;
            /** Day Type */
            day_type: string;
            holiday: components["schemas"]["PlanHoliday"] | null;
            /** Vacation */
            vacation: boolean;
            /** Entries */
            entries: components["schemas"]["PlanEntryOut"][];
        };
        /** PlanEntryOut */
        PlanEntryOut: {
            /** Kind */
            kind: string;
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Date */
            date: string | null;
            /** Time */
            time: string | null;
            /** Is Done */
            is_done: boolean;
            /** Is Overdue */
            is_overdue: boolean;
            /** Status */
            status: string | null;
            /** Category Emoji */
            category_emoji: string | null;
            /** Category Title */
            category_title: string | null;
            /** Meta */
            meta: {
                [key: string]: unknown;
            };
        };
        /** PlanFact */
        PlanFact: {
            /** Plan */
            plan: number;
            /** Fact */
            fact: number;
        };
        /** PlanHoliday */
        PlanHoliday: {
            /** Name */
            name: string;
            /** Icon */
            icon: string;
            /** Theme */
            theme: string;
        };
        /** PlanOut */
        PlanOut: {
            /** Tab */
            tab: string;
            /** Range Days */
            range_days: number;
            /** Today */
            today: string;
            summary: components["schemas"]["PlanSummaryOut"];
            today_progress: components["schemas"]["PlanProgressOut"];
            /** Day Groups */
            day_groups: components["schemas"]["PlanDayGroupOut"][];
            /** Done Today */
            done_today: components["schemas"]["PlanEntryOut"][];
        };
        /** PlanProgressOut */
        PlanProgressOut: {
            /** Total */
            total: number;
            /** Done */
            done: number;
            /** Left */
            left: number;
        };
        /**
         * PlanShare
         * @description Вклад одного накопительного плана в месяц.
         */
        PlanShare: {
            /** Plan Id */
            plan_id: number;
            /** Title */
            title: string;
            /** Amount */
            amount: string;
            /** Target Amount */
            target_amount: string;
            /** Target Month */
            target_month: string;
            /** Repeat Yearly */
            repeat_yearly: boolean;
        };
        /** PlanSuggestionOut */
        PlanSuggestionOut: {
            /** Suggestion */
            suggestion: number | null;
            /** Months */
            months: number;
        };
        /** PlanSummaryOut */
        PlanSummaryOut: {
            /** Today Count */
            today_count: number;
            /** Week Count */
            week_count: number;
            /** Overdue Count */
            overdue_count: number;
            /** Done Today Count */
            done_today_count: number;
        };
        /** PlannedAmountChangeOut */
        PlannedAmountChangeOut: {
            /** Effective From */
            effective_from: string;
            /** Amount */
            amount: number;
        };
        /** PlannedOpCreate */
        PlannedOpCreate: {
            /** Kind */
            kind: string;
            /** Title */
            title: string;
            /** Amount */
            amount?: string | null;
            /**
             * Freq
             * @default MONTHLY
             */
            freq: string;
            /**
             * Interval
             * @default 1
             */
            interval: number;
            /** Wallet Id */
            wallet_id?: number | null;
            /** Destination Wallet Id */
            destination_wallet_id?: number | null;
            /** Category Id */
            category_id?: number | null;
            /** From Goal Id */
            from_goal_id?: number | null;
            /** To Goal Id */
            to_goal_id?: number | null;
            /** Active From */
            active_from?: string | null;
            /** Active Until */
            active_until?: string | null;
        };
        /** PlannedOpItem */
        PlannedOpItem: {
            /** Template Id */
            template_id: number;
            /** Title */
            title: string;
            /** Kind */
            kind: string;
            /**
             * Amount
             * @description Сумма шаблона — до первой строки графика (её правит поле «Сумма»).
             */
            amount: string | null;
            /**
             * Amount Now
             * @description Сумма, которая действует сегодня, с учётом графика.
             */
            amount_now: string | null;
            /** @description Ближайшее изменение суммы по графику. */
            next_change: components["schemas"]["AmountChangeOut"] | null;
            /**
             * Amount Changes
             * @description График сумм по возрастанию даты.
             */
            amount_changes: components["schemas"]["AmountChangeOut"][];
            /** Wallet Id */
            wallet_id: number | null;
            /** Wallet Title */
            wallet_title: string | null;
            /** Destination Wallet Id */
            destination_wallet_id: number | null;
            /** Destination Wallet Title */
            destination_wallet_title: string | null;
            /** Category Id */
            category_id: number | null;
            /** From Goal Id */
            from_goal_id: number | null;
            /** To Goal Id */
            to_goal_id: number | null;
            /** Freq */
            freq: string | null;
            /**
             * Interval
             * @default 1
             */
            interval: number;
            /** Active From */
            active_from: string;
            /** Active Until */
            active_until: string | null;
            /** Is Archived */
            is_archived: boolean;
        };
        /** PlannedOpUpdate */
        PlannedOpUpdate: {
            /** Title */
            title?: string | null;
            /** Amount */
            amount?: string | null;
            /** Amount Changes */
            amount_changes?: components["schemas"]["AmountChangeIn"][] | null;
            /** Active Until */
            active_until?: string | null;
            /** Wallet Id */
            wallet_id?: number | null;
            /** Destination Wallet Id */
            destination_wallet_id?: number | null;
            /** Category Id */
            category_id?: number | null;
            /** From Goal Id */
            from_goal_id?: number | null;
            /** To Goal Id */
            to_goal_id?: number | null;
        };
        /** PokemonCardOut */
        PokemonCardOut: {
            /** Id */
            id: string;
            /** Name */
            name: string;
            /** Set Id */
            set_id: string;
            /** Set Name */
            set_name: string;
            /** Number */
            number: string;
            /** Rarity */
            rarity: string | null;
            /** Supertype */
            supertype: string | null;
            /** Image Url Small */
            image_url_small: string | null;
            /** Image Url Large */
            image_url_large: string | null;
        };
        /** PreviewSavingPlanBody */
        PreviewSavingPlanBody: {
            /** Target Amount */
            target_amount: string;
            /** Start Month */
            start_month: string;
            /** Target Month */
            target_month: string;
            /**
             * Save In Target Month
             * @default false
             */
            save_in_target_month: boolean;
            /**
             * Repeat Yearly
             * @default false
             */
            repeat_yearly: boolean;
            /**
             * Round To 100
             * @default true
             */
            round_to_100: boolean;
            /** Goal Id */
            goal_id?: number | null;
            /** Plan Id */
            plan_id?: number | null;
        };
        /** PriceHistoryOut */
        PriceHistoryOut: {
            /** Id */
            id: number;
            /**
             * Valued At
             * Format: date
             */
            valued_at: string;
            /** Value */
            value: number;
            /** Note */
            note: string | null;
        };
        /** ProfileOut */
        ProfileOut: {
            /** Email */
            email: string;
            /** Registration Date */
            registration_date: string;
            /** Days In System */
            days_in_system: number;
            xp: components["schemas"]["XpLevelOut"];
            /** Level Title */
            level_title: string;
            /** Recent Xp Events */
            recent_xp_events: components["schemas"]["XpEventOut"][];
            /** Daily Xp */
            daily_xp: components["schemas"]["DailyXpOut"][];
            /** Daily Xp Total */
            daily_xp_total: number;
            /** Monthly Xp */
            monthly_xp: components["schemas"]["MonthlyXpOut"][];
            /** Current Month Label */
            current_month_label: string;
            activity: components["schemas"]["ActivityOut"];
            /** Theme */
            theme: string | null;
            /** Enable Task Expense Link */
            enable_task_expense_link: boolean;
            /** Enable Task Templates */
            enable_task_templates: boolean;
            /** Enable Task Reschedule Reasons */
            enable_task_reschedule_reasons: boolean;
            /** Digest Morning */
            digest_morning: boolean;
            /** Digest Evening */
            digest_evening: boolean;
        };
        /** ProgressBlock */
        ProgressBlock: {
            /** Total */
            total: number;
            /** Done */
            done: number;
            /** Left */
            left: number;
        };
        /** ProposalOut */
        ProposalOut: {
            /** Operation Type */
            operation_type: string;
            /** Amount */
            amount: string | null;
            /** Description */
            description: string;
            /** Occurred At */
            occurred_at: string | null;
            /** Category Id */
            category_id: number | null;
            /** Category Alternatives */
            category_alternatives: number[];
            /** Wallet Id */
            wallet_id: number | null;
            /** To Goal Id */
            to_goal_id: number | null;
            /** Merchant */
            merchant: string | null;
            /** Confidence */
            confidence: string;
            /** Reason */
            reason: string;
            /** Duplicate Hint */
            duplicate_hint: string | null;
        };
        /** PublicList */
        PublicList: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** List Type */
            list_type: string;
            /** Slug */
            slug: string;
            /** Is Public */
            is_public: boolean;
            /** Groups */
            groups: components["schemas"]["ListGroupOut"][];
            /** Items */
            items: components["schemas"]["PublicListItem"][];
        };
        /**
         * PublicListItem
         * @description Позиция в публичной ссылке: только то, что видно гостю.
         *
         *     Список полей — явный: гость не должен видеть ни id задач и плановых
         *     операций владельца, ни его дат. Новое поле позиции само сюда не попадёт.
         */
        PublicListItem: {
            /** Id */
            id: number;
            /** List Id */
            list_id: number;
            /** Group Id */
            group_id: number | null;
            /** Title */
            title: string;
            /** Note */
            note: string | null;
            /** Url */
            url: string | null;
            /** Image Url */
            image_url: string | null;
            /** Price */
            price: string | null;
            /** Currency */
            currency: string;
            /** Status */
            status: string;
            /** Reserved By */
            reserved_by: string | null;
            /** Sort Order */
            sort_order: number;
        };
        /** PushKeys */
        PushKeys: {
            /** P256Dh */
            p256dh: string;
            /** Auth */
            auth: string;
        };
        /** PushStatusOut */
        PushStatusOut: {
            /** Subscribed */
            subscribed: boolean;
            /** Count */
            count: number;
        };
        /**
         * RecurrenceInput
         * @description Повторение события в терминах интерфейса.
         *
         *     freq = None означает «не повторять»: правило отвязывается, будущие
         *     порождённые им вхождения удаляются.
         */
        RecurrenceInput: {
            /** Freq */
            freq?: string | null;
            /** Start Date Rule */
            start_date_rule?: string | null;
            /** Start Date */
            start_date?: string | null;
            /** Until Date */
            until_date?: string | null;
            /** Rec Weekdays */
            rec_weekdays?: string | null;
            /** Rec Day */
            rec_day?: number | null;
            /** Rec Month */
            rec_month?: number | null;
            /** Rec Day Yearly */
            rec_day_yearly?: number | null;
            /** Rec Interval */
            rec_interval?: number | null;
        };
        /** RecurringScheduleOut */
        RecurringScheduleOut: {
            /** Scheduled */
            scheduled: number;
            /** Done */
            done: number;
            /** Skipped */
            skipped: number;
            /** Missed */
            missed: number;
            /** Rate */
            rate: number | null;
        };
        /** ReminderPresetItem */
        ReminderPresetItem: {
            /** Id */
            id: number;
            /** Label */
            label: string;
            /** Offset Minutes */
            offset_minutes: number;
        };
        /** RenameWalletRequest */
        RenameWalletRequest: {
            /** Title */
            title: string;
        };
        /**
         * RenewRequest
         * @description Продление одним действием: меняется только срок.
         *
         *     member_id = None — своя часть подписки (paid_until_self),
         *     иначе — конкретный участник.
         */
        RenewRequest: {
            /** Member Id */
            member_id?: number | null;
            /** Paid Until */
            paid_until: string;
        };
        /** ReorderTasksRequest */
        ReorderTasksRequest: {
            /** Ordered Ids */
            ordered_ids: number[];
        };
        /** RescheduleOccurrenceRequest */
        RescheduleOccurrenceRequest: {
            /** New Date */
            new_date: string;
        };
        /** RescheduleTaskOccurrenceRequest */
        RescheduleTaskOccurrenceRequest: {
            /** New Date */
            new_date: string;
        };
        /** RescheduleTopOut */
        RescheduleTopOut: {
            /** Task Id */
            task_id: number;
            /** Title */
            title: string;
            /** Count */
            count: number;
        };
        /** ReserveRequest */
        ReserveRequest: {
            /** Reserved By */
            reserved_by: string;
        };
        /** ResolveRequest */
        ResolveRequest: {
            /** Ops */
            ops: components["schemas"]["ResolvedOp"][];
            /**
             * Discarded
             * @default false
             */
            discarded: boolean;
        };
        /**
         * ResolvedOp
         * @description Операция в том виде, в котором юзер её сохранил (или отклонил).
         */
        ResolvedOp: {
            /** Operation Type */
            operation_type: string;
            /** Amount */
            amount?: string | null;
            /**
             * Description
             * @default
             */
            description: string;
            /** Category Id */
            category_id?: number | null;
            /** Wallet Id */
            wallet_id?: number | null;
            /** To Goal Id */
            to_goal_id?: number | null;
            /** Merchant */
            merchant?: string | null;
            /**
             * Saved
             * @default true
             */
            saved: boolean;
            /** Transaction Id */
            transaction_id?: number | null;
        };
        /** RuleItem */
        RuleItem: {
            /** Id */
            id: number;
            /** Merchant Key */
            merchant_key: string;
            /** Category Id */
            category_id: number | null;
            /** Category Title */
            category_title: string | null;
            /** Wallet Id */
            wallet_id: number | null;
            /** Wallet Title */
            wallet_title: string | null;
            /** Hits */
            hits: number;
            /** Last Used At */
            last_used_at: string | null;
        };
        /** RulePatch */
        RulePatch: {
            /** Category Id */
            category_id?: number | null;
        };
        /** SaveBudgetPlanRequest */
        SaveBudgetPlanRequest: {
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Lines */
            lines: components["schemas"]["BudgetPlanLine"][];
            /** Variant Id */
            variant_id?: number | null;
        };
        /** SaveGoalPlanRequest */
        SaveGoalPlanRequest: {
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Lines */
            lines: components["schemas"]["GoalPlanLine"][];
            /** Variant Id */
            variant_id?: number | null;
            /**
             * Plan Type
             * @default goal
             */
            plan_type: string;
        };
        /** SavingPlanBody */
        SavingPlanBody: {
            /** Goal Id */
            goal_id: number;
            /**
             * Title
             * @default
             */
            title: string;
            /** Target Amount */
            target_amount: string;
            /** Start Month */
            start_month: string;
            /** Target Month */
            target_month: string;
            /**
             * Save In Target Month
             * @default false
             */
            save_in_target_month: boolean;
            /**
             * Repeat Yearly
             * @default false
             */
            repeat_yearly: boolean;
            /**
             * Withdraw In Target
             * @default true
             */
            withdraw_in_target: boolean;
            /** Expense Category Id */
            expense_category_id?: number | null;
            /**
             * Round To 100
             * @default true
             */
            round_to_100: boolean;
        };
        /** SavingPlanItem */
        SavingPlanItem: {
            /** Id */
            id: number;
            /** Goal Id */
            goal_id: number;
            /** Goal Title */
            goal_title: string;
            /** Title */
            title: string;
            /** Target Amount */
            target_amount: string;
            /** Start Month */
            start_month: string;
            /** Target Month */
            target_month: string;
            /** Save In Target Month */
            save_in_target_month: boolean;
            /** Repeat Yearly */
            repeat_yearly: boolean;
            /** Is Active */
            is_active: boolean;
            /** Withdraw In Target */
            withdraw_in_target: boolean;
            /** Expense Category Id */
            expense_category_id: number | null;
            /** Round To 100 */
            round_to_100: boolean;
            schedule: components["schemas"]["SavingPlanSchedule"] | null;
            /** Is Finished */
            is_finished: boolean;
        };
        /**
         * SavingPlanMonth
         * @description Один месяц окна: что в бюджете сейчас и что станет.
         */
        SavingPlanMonth: {
            /** Month */
            month: string;
            /** Current */
            current: string;
            /** Next */
            next: string;
            /** Manual */
            manual: boolean;
        };
        /** SavingPlanSchedule */
        SavingPlanSchedule: {
            /** First Month */
            first_month: string;
            /** Last Month */
            last_month: string;
            /** Months */
            months: number;
            /** Monthly Amount */
            monthly_amount: string;
            /**
             * Total
             * @default 0
             */
            total: string;
            /**
             * Rows
             * @default []
             */
            rows: components["schemas"]["SavingPlanMonth"][];
        };
        /** SearchHit */
        SearchHit: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Subtitle */
            subtitle: string | null;
            /** Date */
            date: string | null;
            /** Url */
            url: string;
            /** Is Archived */
            is_archived: boolean;
        };
        /** SearchOut */
        SearchOut: {
            /** Tasks */
            tasks: components["schemas"]["SearchHit"][];
            /** Events */
            events: components["schemas"]["SearchHit"][];
            /** Operations */
            operations: components["schemas"]["SearchHit"][];
            /** Transactions */
            transactions: components["schemas"]["SearchHit"][];
            /** Habits */
            habits: components["schemas"]["SearchHit"][];
            /** Goals */
            goals: components["schemas"]["SearchHit"][];
            /** Subscriptions */
            subscriptions: components["schemas"]["SearchHit"][];
            /** Contacts */
            contacts: components["schemas"]["SearchHit"][];
            /** Articles */
            articles: components["schemas"]["SearchHit"][];
            /** Total */
            total: number;
        };
        /** SetMandatoryRequest */
        SetMandatoryRequest: {
            /** Value */
            value: boolean;
        };
        /** SetRegularOut */
        SetRegularOut: {
            /** Ok */
            ok: boolean;
            /** Is Regular */
            is_regular: boolean;
        };
        /** SettingsIn */
        SettingsIn: {
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /** Quiet Start */
            quiet_start?: string | null;
            /** Quiet End */
            quiet_end?: string | null;
            /**
             * Ch Telegram
             * @default false
             */
            ch_telegram: boolean;
            /**
             * Ch Email
             * @default false
             */
            ch_email: boolean;
        };
        /** SettingsOut */
        SettingsOut: {
            /** Enabled */
            enabled: boolean;
            /** Quiet Start */
            quiet_start: string | null;
            /** Quiet End */
            quiet_end: string | null;
            /** Ch Telegram */
            ch_telegram: boolean;
            /** Ch Email */
            ch_email: boolean;
            /** Telegram Connected */
            telegram_connected: boolean;
            /** Telegram Chat Id */
            telegram_chat_id: string | null;
            /** Telegram Bot Token Set */
            telegram_bot_token_set: boolean;
            /** Rules */
            rules: components["schemas"]["NotificationRuleOut"][];
            /** Kinds */
            kinds: components["schemas"]["NotificationKindOut"][];
        };
        /** SharedListOut */
        SharedListOut: {
            /** Id */
            id: number;
            /** Account Id */
            account_id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** List Type */
            list_type: string;
            /** Slug */
            slug: string;
            /** Is Public */
            is_public: boolean;
            /** Custom Statuses */
            custom_statuses: components["schemas"]["ListStatusDef"][] | null;
            /** Budget Amount */
            budget_amount: string | null;
            /** Period From */
            period_from: string | null;
            /** Period To */
            period_to: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Groups */
            groups: components["schemas"]["ListGroupOut"][];
            /** Items */
            items: components["schemas"]["ListItemOut"][];
        };
        /** ShoppingItem */
        ShoppingItem: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Status */
            status: string;
            /** Sort Order */
            sort_order: number;
            /** Price */
            price: number | null;
            /**
             * Currency
             * @default RUB
             */
            currency: string;
            /** Want By */
            want_by: string | null;
        };
        /**
         * SlowItem
         * @description Один из самых долгих запросов за сутки — с разбивкой времени.
         */
        SlowItem: {
            /**
             * Occurred At
             * Format: date-time
             */
            occurred_at: string;
            /** Method */
            method: string;
            /** Path */
            path: string;
            /** Duration Ms */
            duration_ms: number;
            /** Detail */
            detail: string | null;
        };
        /** SlowPath */
        SlowPath: {
            /** Method */
            method: string;
            /** Path */
            path: string;
            /** Count */
            count: number;
            /** Max Ms */
            max_ms: number;
            /** Avg Ms */
            avg_ms: number;
        };
        /** SlowSummary */
        SlowSummary: {
            /** Count */
            count: number;
            /** Top */
            top: components["schemas"]["SlowPath"][];
        };
        /** StatsEventItemOut */
        StatsEventItemOut: {
            /** Event Id */
            event_id: number;
            /** Title */
            title: string;
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Time */
            time: string | null;
            /** Days Until */
            days_until: number;
            /** Emoji */
            emoji: string | null;
            /** Birthday Age */
            birthday_age: number | null;
        };
        /** StatsPeriodOut */
        StatsPeriodOut: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "week" | "month" | "quarter" | "year";
            /** Offset */
            offset: number;
            /** Label */
            label: string;
            /** Prev Label */
            prev_label: string;
            /**
             * Start
             * Format: date
             */
            start: string;
            /**
             * End
             * Format: date
             */
            end: string;
            /**
             * To
             * Format: date
             */
            to: string;
            /**
             * Prev Start
             * Format: date
             */
            prev_start: string;
            /**
             * Prev To
             * Format: date
             */
            prev_to: string;
            /** Is Current */
            is_current: boolean;
            /** Days Elapsed */
            days_elapsed: number;
            /** Days Total */
            days_total: number;
        };
        /** StreakOut */
        StreakOut: {
            /** Current */
            current: number;
            /** Best */
            best: number;
        };
        /** SubscribeRequest */
        SubscribeRequest: {
            /** Endpoint */
            endpoint: string;
            keys: components["schemas"]["PushKeys"];
        };
        /** SubscriptionItem */
        SubscriptionItem: {
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Paid Until Self */
            paid_until_self: string | null;
            /** Days Left Self */
            days_left_self: number | null;
            /** Members */
            members: components["schemas"]["MemberItem"][];
            /** Total Members */
            total_members: number;
            /** Is Archived */
            is_archived: boolean;
        };
        /** SuggestCategoryRequest */
        SuggestCategoryRequest: {
            /** Amount */
            amount: string;
            /** Wallet Id */
            wallet_id?: number | null;
            /** Operation Type */
            operation_type: string;
            /** Hour */
            hour?: number | null;
            /** Description */
            description?: string | null;
            /** Date */
            date?: string | null;
        };
        /** SuggestCategoryResult */
        SuggestCategoryResult: {
            /** Category Id */
            category_id: number;
            /** Confidence */
            confidence: number;
            /**
             * Exact
             * @default false
             */
            exact: boolean;
            /**
             * Reason
             * @default
             */
            reason: string;
        };
        /** TaskGoalOption */
        TaskGoalOption: {
            /** Id */
            id: number;
            /** Year */
            year: number;
            /** Title */
            title: string;
        };
        /** TaskItem */
        TaskItem: {
            /** Task Id */
            task_id: number;
            /** Title */
            title: string;
            /** Note */
            note: string | null;
            /** Status */
            status: string;
            /** Due Date */
            due_date: string | null;
            /** Due Time */
            due_time: string | null;
            /** Due Kind */
            due_kind: string | null;
            /** Completed At */
            completed_at: string | null;
            /** Project Id */
            project_id: number | null;
            /** List Id */
            list_id: number | null;
            /** Category Id */
            category_id: number | null;
            /** Category Emoji */
            category_emoji: string | null;
            /** Is Overdue */
            is_overdue: boolean;
            /**
             * Is Recurring
             * @default false
             */
            is_recurring: boolean;
            /** Occurrence Id */
            occurrence_id: number | null;
            /**
             * Tag Ids
             * @default []
             */
            tag_ids: number[];
        };
        /** TaskOverdueOut */
        TaskOverdueOut: {
            /** Count */
            count: number;
            /** Items */
            items: components["schemas"]["OverdueTaskOut"][];
        };
        /** TaskPresetItem */
        TaskPresetItem: {
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Title Template */
            title_template: string;
            /** Description Template */
            description_template: string | null;
            /** Default Task Category Id */
            default_task_category_id: number | null;
            /**
             * Is Active
             * @default true
             */
            is_active: boolean;
            /**
             * Sort Order
             * @default 0
             */
            sort_order: number;
        };
        /** TaskReminderItem */
        TaskReminderItem: {
            /** Id */
            id: number;
            /** Reminder Kind */
            reminder_kind: string;
            /** Offset Minutes */
            offset_minutes: number;
            /** Fixed Time */
            fixed_time: string | null;
        };
        /** TaskSeriesPointOut */
        TaskSeriesPointOut: {
            /** Label */
            label: string;
            /**
             * Start
             * Format: date
             */
            start: string;
            /**
             * End
             * Format: date
             */
            end: string;
            /** Done */
            done: number | null;
            /** Created */
            created: number | null;
        };
        /** TaskStatsOut */
        TaskStatsOut: {
            period: components["schemas"]["StatsPeriodOut"];
            /** Insights */
            insights: components["schemas"]["InsightOut"][];
            totals: components["schemas"]["TaskTotalsOut"];
            overdue: components["schemas"]["TaskOverdueOut"];
            recurring_schedule: components["schemas"]["RecurringScheduleOut"];
            /** Series */
            series: components["schemas"]["TaskSeriesPointOut"][];
            /** Calendar */
            calendar: components["schemas"]["DayValueOut"][];
            /** Weekdays */
            weekdays: components["schemas"]["WeekdayCountOut"][];
            /** Hours */
            hours: components["schemas"]["HourCountOut"][];
            /** Categories */
            categories: components["schemas"]["CountItemOut"][];
            streak: components["schemas"]["StreakOut"];
            /** Reschedule Top */
            reschedule_top: components["schemas"]["RescheduleTopOut"][];
        };
        /** TaskTemplateItem */
        TaskTemplateItem: {
            /** Template Id */
            template_id: number;
            /** Title */
            title: string;
            /** Note */
            note: string | null;
            /** Category Id */
            category_id: number | null;
            /** Category Emoji */
            category_emoji: string | null;
            /** Freq */
            freq: string;
            /** Interval */
            interval: number;
            /** Anchor */
            anchor: string;
            /**
             * Active From
             * Format: date
             */
            active_from: string;
            /** Active Until */
            active_until: string | null;
            /** Is Archived */
            is_archived: boolean;
            /** Next Occurrence */
            next_occurrence: string | null;
        };
        /** TaskTotalsOut */
        TaskTotalsOut: {
            /** Done */
            done: number;
            /** Prev Done */
            prev_done: number;
            /** One Off */
            one_off: number;
            /** Recurring */
            recurring: number;
            /** Created */
            created: number;
            /** Prev Created */
            prev_created: number;
            /** On Time Rate */
            on_time_rate: number | null;
            /** Prev On Time Rate */
            prev_on_time_rate: number | null;
            /** With Due */
            with_due: number;
            /** Avg Per Day */
            avg_per_day: number;
            /** Reschedules */
            reschedules: number;
            /** Prev Reschedules */
            prev_reschedules: number;
        };
        /** TelegramIn */
        TelegramIn: {
            /**
             * Bot Token
             * @default
             */
            bot_token: string;
            /**
             * Chat Id
             * @default
             */
            chat_id: string;
        };
        /** TestConnectionResponse */
        TestConnectionResponse: {
            /** Ok */
            ok: boolean;
            /** Error */
            error: string | null;
            /** Model Used */
            model_used: string | null;
        };
        /** TodayBlock */
        TodayBlock: {
            /** Overdue */
            overdue: components["schemas"]["DashboardItem"][];
            /** Active */
            active: components["schemas"]["DashboardItem"][];
            /** Done */
            done: components["schemas"]["DashboardItem"][];
            /** Events */
            events: components["schemas"]["DashboardItem"][];
            progress: components["schemas"]["ProgressBlock"];
            holiday: components["schemas"]["HolidayInfo"] | null;
            /**
             * Vacation
             * @default false
             */
            vacation: boolean;
            /** Vacation End */
            vacation_end: string | null;
        };
        /** ToggleGoalVisibilityBody */
        ToggleGoalVisibilityBody: {
            /** Goal Id */
            goal_id: number;
            /** Hidden */
            hidden: boolean;
            /**
             * Section
             * @default goal
             */
            section: string;
            /** Variant Id */
            variant_id?: number | null;
        };
        /** ToggleVisibilityBody */
        ToggleVisibilityBody: {
            /** Category Id */
            category_id: number;
            /** Hidden */
            hidden: boolean;
            /** Variant Id */
            variant_id?: number | null;
        };
        /** TokenResponse */
        TokenResponse: {
            /** Token */
            token: string;
            /** Enabled */
            enabled: boolean;
        };
        /** TransactionItem */
        TransactionItem: {
            /** Transaction Id */
            transaction_id: number;
            /** Operation Type */
            operation_type: string;
            /** Amount */
            amount: string;
            /** Currency */
            currency: string;
            /** Wallet Id */
            wallet_id: number | null;
            /** From Wallet Id */
            from_wallet_id: number | null;
            /** To Wallet Id */
            to_wallet_id: number | null;
            /** Category Id */
            category_id: number | null;
            /** Category Title */
            category_title: string | null;
            /** Description */
            description: string;
            /** Occurred At */
            occurred_at: string;
            /** Budget Month */
            budget_month: string | null;
        };
        /** TransactionsPage */
        TransactionsPage: {
            /** Total */
            total: number;
            /** Page */
            page: number;
            /** Per Page */
            per_page: number;
            /** Pages */
            pages: number;
            /** Totals */
            totals: {
                [key: string]: number;
            };
            /** Items */
            items: components["schemas"]["TransactionItem"][];
        };
        /** UiPrefsIn */
        UiPrefsIn: {
            /** Key */
            key: string;
            /** Value */
            value: {
                [key: string]: unknown;
            };
        };
        /** UiPrefsOut */
        UiPrefsOut: {
            /** Ui Prefs */
            ui_prefs: {
                [key: string]: unknown;
            };
        };
        /** UpcomingOccurrence */
        UpcomingOccurrence: {
            /** Id */
            id: number;
            /** Template Id */
            template_id: number;
            /** Title */
            title: string;
            /** Kind */
            kind: string;
            /** Amount */
            amount: string | null;
            /** Scheduled Date */
            scheduled_date: string;
            /** Status */
            status: string;
            /** Is Overdue */
            is_overdue: boolean;
            /** Wallet Id */
            wallet_id: number | null;
            /** Destination Wallet Id */
            destination_wallet_id: number | null;
            /** Category Id */
            category_id: number | null;
            /** From Goal Id */
            from_goal_id: number | null;
            /** To Goal Id */
            to_goal_id: number | null;
        };
        /** UpcomingPayment */
        UpcomingPayment: {
            /** Occurrence Id */
            occurrence_id: number;
            /** Template Id */
            template_id: number;
            /** Title */
            title: string;
            /** Scheduled Date */
            scheduled_date: string;
            /** Kind */
            kind: string;
            /** Kind Label */
            kind_label: string;
            /** Amount */
            amount: number | null;
            /** Amount Formatted */
            amount_formatted: string;
            /** Days Until */
            days_until: number;
            /** Wallet Id */
            wallet_id: number | null;
            /** Destination Wallet Id */
            destination_wallet_id: number | null;
            /** Category Id */
            category_id: number | null;
            /** From Goal Id */
            from_goal_id: number | null;
            /** To Goal Id */
            to_goal_id: number | null;
        };
        /** UpdateCounterRequest */
        UpdateCounterRequest: {
            /** Title */
            title?: string | null;
            /** Emoji */
            emoji?: string | null;
            /** Mode */
            mode?: string | null;
            /** Source Category Id */
            source_category_id?: number | null;
            /** Period Type */
            period_type?: string | null;
            /** Sort Order */
            sort_order?: number | null;
        };
        /** UpdateEventRequest */
        UpdateEventRequest: {
            /** Title */
            title?: string | null;
            /** Description */
            description?: string | null;
            /** Category Id */
            category_id?: number | null;
            /** Completion Mode */
            completion_mode?: string | null;
            /** Default Start Time */
            default_start_time?: string | null;
            /** Default End Time */
            default_end_time?: string | null;
        };
        /** UpdateFinCategoryRequest */
        UpdateFinCategoryRequest: {
            /** Title */
            title?: string | null;
            /** Color */
            color?: string | null;
            /** Emoji */
            emoji?: string | null;
            /** Half Default */
            half_default?: ("FIRST" | "SECOND" | "EQUAL") | null;
        };
        /** UpdateGoalBody */
        UpdateGoalBody: {
            /** Title */
            title?: string | null;
            /** Target Amount */
            target_amount?: string | null;
        };
        /** UpdateGroupRequest */
        UpdateGroupRequest: {
            /** Title */
            title?: string | null;
            /** Sort Order */
            sort_order?: number | null;
            /** Color */
            color?: string | null;
        };
        /** UpdateHabitRequest */
        UpdateHabitRequest: {
            /** Title */
            title?: string | null;
            /** Note */
            note?: string | null;
            /** Level */
            level?: number | null;
            /** Category Id */
            category_id?: number | null;
            /** Reminder Time */
            reminder_time?: string | null;
        };
        /** UpdateItemRequest */
        UpdateItemRequest: {
            /** Title */
            title?: string | null;
            /** Group Id */
            group_id?: number | null;
            /** Note */
            note?: string | null;
            /** Url */
            url?: string | null;
            /** Image Url */
            image_url?: string | null;
            /** Price */
            price?: number | null;
            /** Currency */
            currency?: string | null;
            /** Want By */
            want_by?: string | null;
            /** Status */
            status?: string | null;
            /** Sort Order */
            sort_order?: number | null;
        };
        /** UpdateListRequest */
        UpdateListRequest: {
            /** Title */
            title?: string | null;
            /** Description */
            description?: string | null;
            /** Is Public */
            is_public?: boolean | null;
            /** Custom Statuses */
            custom_statuses?: components["schemas"]["ListStatusDef"][] | null;
            /** Budget Amount */
            budget_amount?: string | null;
            /** Period From */
            period_from?: string | null;
            /** Period To */
            period_to?: string | null;
        };
        /** UpdateMemberRequest */
        UpdateMemberRequest: {
            /** Paid Until */
            paid_until?: string | null;
            /** Payment Per Month */
            payment_per_month?: number | null;
        };
        /** UpdatePlanItemRequest */
        UpdatePlanItemRequest: {
            /** Title */
            title?: string | null;
            /** Amount */
            amount?: string | null;
            /** Sort Order */
            sort_order?: number | null;
        };
        /** UpdateSavingPlanBody */
        UpdateSavingPlanBody: {
            /** Title */
            title?: string | null;
            /** Target Amount */
            target_amount?: string | null;
            /** Start Month */
            start_month?: string | null;
            /** Target Month */
            target_month?: string | null;
            /** Save In Target Month */
            save_in_target_month?: boolean | null;
            /** Repeat Yearly */
            repeat_yearly?: boolean | null;
            /** Is Active */
            is_active?: boolean | null;
            /** Withdraw In Target */
            withdraw_in_target?: boolean | null;
            /** Round To 100 */
            round_to_100?: boolean | null;
            /** Expense Category Id */
            expense_category_id?: number | null;
        };
        /** UpdateSubscriptionRequest */
        UpdateSubscriptionRequest: {
            /** Name */
            name?: string | null;
            /** Paid Until Self */
            paid_until_self?: string | null;
        };
        /** UpdateTaskPresetRequest */
        UpdateTaskPresetRequest: {
            /** Name */
            name?: string | null;
            /** Title Template */
            title_template?: string | null;
            /** Description Template */
            description_template?: string | null;
            /** Default Task Category Id */
            default_task_category_id?: number | null;
            /** Is Active */
            is_active?: boolean | null;
        };
        /** UpdateTaskRequest */
        UpdateTaskRequest: {
            /** Title */
            title?: string | null;
            /** Note */
            note?: string | null;
            /** Due Date */
            due_date?: string | null;
            /** Due Time */
            due_time?: string | null;
            /** Category Id */
            category_id?: number | null;
            /** List Id */
            list_id?: number | null;
            /** Year Goal Id */
            year_goal_id?: number | null;
        };
        /** UpdateTaskTemplateRequest */
        UpdateTaskTemplateRequest: {
            /** Title */
            title?: string | null;
            /** Note */
            note?: string | null;
            /** Category Id */
            category_id?: number | null;
            /** Active Until */
            active_until?: string | null;
            /** Freq */
            freq?: string | null;
            /** Interval */
            interval?: number | null;
            /** Anchor */
            anchor?: string | null;
        };
        /** UpdateTransactionRequest */
        UpdateTransactionRequest: {
            /** Amount */
            amount?: string | null;
            /** Wallet Id */
            wallet_id?: number | null;
            /** Category Id */
            category_id?: number | null;
            /** Description */
            description?: string | null;
            /** List Id */
            list_id?: number | null;
            /** Budget Month */
            budget_month?: string | null;
        };
        /** UpdateWorkCategoryRequest */
        UpdateWorkCategoryRequest: {
            /** Title */
            title?: string | null;
            /** Emoji */
            emoji?: string | null;
        };
        /** UserMeResponse */
        UserMeResponse: {
            /** Id */
            id: number;
            /** Email */
            email: string;
            /** Theme */
            theme: string | null;
            /** Is Admin */
            is_admin: boolean;
            /** Onboarding Done */
            onboarding_done: boolean;
            /** Enable Task Expense Link */
            enable_task_expense_link: boolean;
            /** Enable Task Templates */
            enable_task_templates: boolean;
            /** Enable Task Reschedule Reasons */
            enable_task_reschedule_reasons: boolean;
            /**
             * Vacation
             * @default false
             */
            vacation: boolean;
            /** Vacation End */
            vacation_end: string | null;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input: unknown;
            /** Context */
            ctx: Record<string, never>;
        };
        /** VapidKeyOut */
        VapidKeyOut: {
            /** Key */
            key: string;
        };
        /** VerdictIn */
        VerdictIn: {
            /** Year */
            year: number;
            /** Month */
            month: number;
            /** Category Id */
            category_id: number;
            /** Verdict */
            verdict: string | null;
        };
        /** VersionOut */
        VersionOut: {
            /** Version */
            version: string;
            /** Build Time */
            build_time: string | null;
        };
        /** WalletItem */
        WalletItem: {
            /** Wallet Id */
            wallet_id: number;
            /** Title */
            title: string;
            /** Currency */
            currency: string;
            /** Wallet Type */
            wallet_type: string;
            /** Balance */
            balance: string;
            /** Delta 30D */
            delta_30d: string;
            /** Operations Count 90D */
            operations_count_90d: number;
            /** Last Operation At */
            last_operation_at: string | null;
            /** Is Archived */
            is_archived: boolean;
        };
        /** WeekEvent */
        WeekEvent: {
            /** Event Id */
            event_id: number;
            /** Occurrence Id */
            occurrence_id: number;
            /** Title */
            title: string;
            /** Start Date */
            start_date: string;
            /** Start Time */
            start_time: string | null;
            /** Category Emoji */
            category_emoji: string | null;
            /** Is Today */
            is_today: boolean;
            /** Person Age */
            person_age: number | null;
            /**
             * Is Jubilee
             * @default false
             */
            is_jubilee: boolean;
            /**
             * Completion Mode
             * @default end_of_day
             */
            completion_mode: string;
            /**
             * Is Completed
             * @default false
             */
            is_completed: boolean;
        };
        /** WeekdayCountOut */
        WeekdayCountOut: {
            /** Day */
            day: string;
            /** Count */
            count: number;
        };
        /** WeekdayRateOut */
        WeekdayRateOut: {
            /** Day */
            day: string;
            /** Rate */
            rate: number | null;
        };
        /** WidgetOut */
        WidgetOut: {
            /** Title */
            title: string;
            /** Rows */
            rows: components["schemas"]["WidgetRow"][];
            /** Empty */
            empty: string;
            /** Url */
            url: string;
        };
        /** WidgetRow */
        WidgetRow: {
            /** Left */
            left: string;
            /**
             * Right
             * @default
             */
            right: string;
            /**
             * Note
             * @default
             */
            note: string;
            /**
             * Tone
             * @default normal
             */
            tone: string;
        };
        /** WidgetTokenOut */
        WidgetTokenOut: {
            /** Token */
            token: string;
            /** Enabled */
            enabled: boolean;
        };
        /** WorkCategoryFullItem */
        WorkCategoryFullItem: {
            /** Category Id */
            category_id: number;
            /** Title */
            title: string;
            /** Emoji */
            emoji: string | null;
            /** Is Archived */
            is_archived: boolean;
            /** Slug */
            slug: string | null;
            /**
             * Is System
             * @default false
             */
            is_system: boolean;
        };
        /** XpEventOut */
        XpEventOut: {
            /** Created At */
            created_at: string;
            /** Description */
            description: string;
            /** Xp Amount */
            xp_amount: number;
            /** Reason */
            reason: string;
        };
        /** XpLevelOut */
        XpLevelOut: {
            /** Level */
            level: number;
            /** Xp Total */
            xp_total: number;
            /** Xp In Level */
            xp_in_level: number;
            /** Xp Needed */
            xp_needed: number;
            /** Progress Pct */
            progress_pct: number;
        };
        /** YearGoalCreate */
        YearGoalCreate: {
            /** Year */
            year: number;
            /** Kind */
            kind: string;
            /** Title */
            title: string;
            /** Target Value */
            target_value?: number | null;
            /** Event Id */
            event_id?: number | null;
        };
        /** YearGoalDetailOut */
        YearGoalDetailOut: {
            goal: components["schemas"]["YearGoalOut"];
            /** Points */
            points: components["schemas"]["YearGoalPoint"][];
            /** Plan */
            plan: components["schemas"]["YearGoalPoint"][];
            /** Tasks */
            tasks: components["schemas"]["YearGoalTask"][];
        };
        /** YearGoalOut */
        YearGoalOut: {
            /** Id */
            id: number;
            /** Year */
            year: number;
            /** Kind */
            kind: string;
            /** Title */
            title: string;
            /** Unit */
            unit: string;
            /** Target Value */
            target_value: number | null;
            /** Start Value */
            start_value: number | null;
            /** Current Value */
            current_value: number | null;
            /** Expected Value */
            expected_value: number | null;
            /** Gap */
            gap: number | null;
            /** Progress */
            progress: number | null;
            /** Status */
            status: string;
            /** Tasks Total */
            tasks_total: number | null;
            /** Tasks Done */
            tasks_done: number | null;
            /** Tasks Overdue */
            tasks_overdue: number | null;
            /** Event Id */
            event_id: number | null;
            /** Event Title */
            event_title: string | null;
            /** Event Done */
            event_done: number | null;
            /** Event Skipped */
            event_skipped: number | null;
            /** Event Max */
            event_max: number | null;
        };
        /** YearGoalPoint */
        YearGoalPoint: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /** Value */
            value: number;
        };
        /** YearGoalTask */
        YearGoalTask: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Due Date */
            due_date: string | null;
            /** Is Done */
            is_done: boolean;
            /** Is Overdue */
            is_overdue: boolean;
        };
        /** YearGoalUpdate */
        YearGoalUpdate: {
            /** Title */
            title?: string | null;
            /** Target Value */
            target_value?: number | null;
        };
        /** YearGoalsOut */
        YearGoalsOut: {
            /** Year */
            year: number;
            /** Phase */
            phase: string;
            /**
             * Today
             * Format: date
             */
            today: string;
            /** Goals */
            goals: components["schemas"]["YearGoalOut"][];
            /** Reached Count */
            reached_count: number;
            /** Total Count */
            total_count: number;
            /** Can Carry Over */
            can_carry_over: boolean;
            /** Prev Year */
            prev_year: number | null;
        };
        /** ReorderItem */
        app__api__v2__budget__ReorderItem: {
            /** Category Id */
            category_id: number;
            /** Sort Order */
            sort_order: number;
        };
        /** ReorderRequest */
        app__api__v2__budget__ReorderRequest: {
            /** Items */
            items: components["schemas"]["app__api__v2__budget__ReorderItem"][];
        };
        /** UpdateOccurrenceRequest */
        app__api__v2__events__UpdateOccurrenceRequest: {
            /** Title */
            title?: string | null;
            /** Description */
            description?: string | null;
            /** Start Date */
            start_date?: string | null;
            /** Start Time */
            start_time?: string | null;
            /** End Date */
            end_date?: string | null;
            /** Category Id */
            category_id?: number | null;
            /** Birth Year */
            birth_year?: number | null;
        };
        /** ReorderItem */
        app__api__v2__goals__ReorderItem: {
            /** Goal Id */
            goal_id: number;
            /** Sort Order */
            sort_order: number;
        };
        /**
         * UpdateOccurrenceRequest
         * @description Правка одного экземпляра — остальные повторы и шаблон не меняются.
         *
         *     scheduled_date — перенос (YYYY-MM-DD); amount — своя сумма этого
         *     экземпляра, null или "" — снова сумма шаблона.
         *     apply_to="following" — сумма для этого и следующих платежей: строка
         *     графика шаблона с даты этого платежа (его scheduled_date).
         */
        app__api__v2__planned_ops__UpdateOccurrenceRequest: {
            /** Scheduled Date */
            scheduled_date?: string | null;
            /** Amount */
            amount?: string | null;
            /**
             * Apply To
             * @default this
             * @enum {string}
             */
            apply_to: "this" | "following";
        };
        /** ReorderRequest */
        app__api__v2__shared_lists__ReorderRequest: {
            /** Ids */
            ids: number[];
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    login_api_v2_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AuthLoginIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthLoginOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    logout_api_v2_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthOkOut"];
                };
            };
        };
    };
    sessions_api_v2_auth_sessions_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthSessionOut"][];
                };
            };
        };
    };
    revoke_session_api_v2_auth_sessions__session_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthOkOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_others_api_v2_auth_sessions_revoke_others_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthRevokedOut"];
                };
            };
        };
    };
    change_password_api_v2_auth_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AuthPasswordIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthOkOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_password_api_v2_auth_reset_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AuthResetIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthOkOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_me_api_v2_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserMeResponse"];
                };
            };
        };
    };
    mark_onboarding_done_api_v2_me_onboarding_done_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    get_dashboard_api_v2_dashboard_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DashboardResponse"];
                };
            };
        };
    };
    list_tasks_api_v2_tasks_get: {
        parameters: {
            query?: {
                status?: string;
                project_id?: number | null;
                list_id?: number | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_task_api_v2_tasks_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateTaskRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_work_categories_api_v2_work_categories_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WorkCategoryFullItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_work_category_api_v2_work_categories_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateWorkCategoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_work_category_api_v2_work_categories__category_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateWorkCategoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_work_category_api_v2_work_categories__category_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_work_category_api_v2_work_categories__category_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reorder_tasks_api_v2_tasks_reorder_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReorderTasksRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    complete_task_api_v2_tasks__task_id__complete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    uncomplete_task_api_v2_tasks__task_id__uncomplete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_task_api_v2_tasks__task_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_task_api_v2_tasks__task_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskItem"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_task_api_v2_tasks__task_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_task_api_v2_tasks__task_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateTaskRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_task_reminders_api_v2_tasks__task_id__reminders_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskReminderItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_task_reminder_api_v2_tasks__task_id__reminders_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddReminderRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskReminderItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_task_reminder_api_v2_tasks__task_id__reminders__reminder_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
                reminder_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    duplicate_task_api_v2_tasks__task_id__duplicate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_task_presets_api_v2_task_presets_get: {
        parameters: {
            query?: {
                include_inactive?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskPresetItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_task_preset_api_v2_task_presets_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateTaskPresetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_task_preset_api_v2_task_presets__preset_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                preset_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateTaskPresetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    move_task_preset_api_v2_task_presets__preset_id__move_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                preset_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MovePresetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_reminder_presets_api_v2_reminder_presets_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReminderPresetItem"][];
                };
            };
        };
    };
    list_task_templates_api_v2_task_templates_get: {
        parameters: {
            query?: {
                archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskTemplateItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_task_template_api_v2_task_templates__template_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                template_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_task_template_api_v2_task_templates__template_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                template_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateTaskTemplateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_task_template_api_v2_task_templates__template_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                template_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    skip_task_occurrence_api_v2_task_occurrences__occurrence_id__skip_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reschedule_task_occurrence_api_v2_task_occurrences__occurrence_id__reschedule_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RescheduleTaskOccurrenceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_attachments_api_v2_tasks__task_id__attachments_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AttachmentItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    upload_attachment_api_v2_tasks__task_id__attachments_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_upload_attachment_api_v2_tasks__task_id__attachments_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AttachmentItem"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_attachment_api_v2_tasks__task_id__attachments__attachment_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
                attachment_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    download_attachment_api_v2_tasks__task_id__attachments__attachment_id__download_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                task_id: number;
                attachment_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_notifications_api_v2_notifications_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NotificationItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    notifications_badge_api_v2_notifications_badge_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BadgeResponse"];
                };
            };
        };
    };
    mark_read_api_v2_notifications__notification_id__read_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                notification_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    mark_all_read_api_v2_notifications_mark_all_read_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    get_settings_api_v2_notification_settings_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SettingsOut"];
                };
            };
        };
    };
    save_settings_api_v2_notification_settings_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SettingsIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_kinds_api_v2_notification_settings_kinds_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["KindsIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    telegram_save_api_v2_notification_settings_telegram_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TelegramIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    telegram_disconnect_api_v2_notification_settings_telegram_disconnect_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    telegram_test_api_v2_notification_settings_telegram_test_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    telegram_webhook_api_v2_telegram_webhook__secret__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                secret: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    [key: string]: unknown;
                };
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_debts_api_v2_debts_get: {
        parameters: {
            query?: {
                status?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DebtsPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_debt_api_v2_debts_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DebtIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_debt_api_v2_debts__debt_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                debt_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_debt_api_v2_debts__debt_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                debt_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DebtPatch"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_payment_api_v2_debts__debt_id__payments__payment_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                debt_id: number;
                payment_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    close_debt_api_v2_debts__debt_id__close_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                debt_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reopen_debt_api_v2_debts__debt_id__reopen_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                debt_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_capital_goal_api_v2_capital_goal_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CapitalGoalState"];
                };
            };
        };
    };
    set_capital_goal_api_v2_capital_goal_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CapitalGoalIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CapitalGoalState"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_capital_goal_api_v2_capital_goal_delete: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    get_capital_history_api_v2_capital_goal_history_get: {
        parameters: {
            query?: {
                period?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CapitalPoint"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_year_goals_api_v2_year_goals_get: {
        parameters: {
            query: {
                year: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["YearGoalsOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_year_goal_api_v2_year_goals_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["YearGoalCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["YearGoalOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    carry_over_year_goals_api_v2_year_goals_carry_over_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CarryOverRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CarryOverOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_task_goal_options_api_v2_year_goals_task_goals_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskGoalOption"][];
                };
            };
        };
    };
    get_event_goal_options_api_v2_year_goals_event_options_get: {
        parameters: {
            query: {
                year: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventGoalOption"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_year_goal_api_v2_year_goals__goal_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                goal_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["YearGoalDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_year_goal_api_v2_year_goals__goal_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                goal_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_year_goal_api_v2_year_goals__goal_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                goal_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["YearGoalUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["YearGoalOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_verdict_api_v2_plan_accuracy_verdict_get: {
        parameters: {
            query: {
                year: number;
                month: number;
                category_id: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_verdict_api_v2_plan_accuracy_verdict_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VerdictIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_habits_api_v2_habits_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HabitItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_habit_api_v2_habits_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateHabitRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    complete_habit_today_api_v2_habits__habit_id__complete_today_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                habit_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    skip_habit_today_api_v2_habits__habit_id__skip_today_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                habit_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_habit_api_v2_habits__habit_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                habit_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_habit_api_v2_habits__habit_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                habit_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateHabitRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_habit_api_v2_habits__habit_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                habit_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    increment_habit_today_api_v2_habits__habit_id__increment_today_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                habit_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    decrement_habit_today_api_v2_habits__habit_id__decrement_today_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                habit_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    complete_habit_occurrence_api_v2_habits_occurrences__occurrence_id__complete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    complete_task_occurrence_api_v2_task_occurrences__occurrence_id__complete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    uncomplete_task_occurrence_api_v2_task_occurrences__occurrence_id__uncomplete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_subscriptions_api_v2_subscriptions_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubscriptionItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_subscription_api_v2_subscriptions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateSubscriptionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_subscription_api_v2_subscriptions__sub_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                sub_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_subscription_api_v2_subscriptions__sub_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                sub_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateSubscriptionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_subscription_api_v2_subscriptions__sub_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                sub_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_member_api_v2_subscriptions__sub_id__members__member_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                sub_id: number;
                member_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_member_api_v2_subscriptions__sub_id__members__member_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                sub_id: number;
                member_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateMemberRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    renew_subscription_api_v2_subscriptions__sub_id__renew_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                sub_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RenewRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    compensate_subscription_api_v2_subscriptions__sub_id__compensate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                sub_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CompensateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_member_api_v2_subscriptions__sub_id__members_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                sub_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddMemberRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_contacts_api_v2_contacts_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContactItem"][];
                };
            };
        };
    };
    create_contact_api_v2_contacts_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ContactCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_contact_api_v2_contacts__contact_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                contact_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_events_api_v2_events_get: {
        parameters: {
            query?: {
                days?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_event_api_v2_events_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateEventRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_occurrence_api_v2_events_occurrences__occurrence_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_occurrence_api_v2_events_occurrences__occurrence_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["app__api__v2__events__UpdateOccurrenceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    duplicate_occurrence_api_v2_events_occurrences__occurrence_id__duplicate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reschedule_occurrence_api_v2_events_occurrences__occurrence_id__reschedule_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RescheduleOccurrenceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_event_templates_api_v2_event_templates_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventTemplateItem"][];
                };
            };
        };
    };
    get_event_api_v2_events__event_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                event_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_event_api_v2_events__event_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                event_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateEventRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_event_recurrence_api_v2_events__event_id__recurrence_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                event_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventRecurrenceOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_event_recurrence_api_v2_events__event_id__recurrence_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                event_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecurrenceInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    complete_occurrence_api_v2_events_occurrences__occurrence_id__complete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    uncomplete_occurrence_api_v2_events_occurrences__occurrence_id__uncomplete_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_event_api_v2_events__event_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                event_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_event_api_v2_events__event_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                event_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_event_reminders_api_v2_events__event_id__reminders_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                event_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventReminderItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_event_reminder_api_v2_events__event_id__reminders_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                event_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddEventReminderRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventReminderItem"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_event_reminder_api_v2_events__event_id__reminders__reminder_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                event_id: number;
                reminder_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rebuild_projector_api_v2_events_rebuild_projector_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    list_wallets_api_v2_wallets_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WalletItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_wallet_api_v2_wallets_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateWalletRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_wallet_api_v2_wallets__wallet_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                wallet_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rename_wallet_api_v2_wallets__wallet_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                wallet_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RenameWalletRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    actualize_balance_api_v2_wallets__wallet_id__actualize_balance_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                wallet_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ActualizeBalanceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_wallet_api_v2_wallets__wallet_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                wallet_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    suggest_fin_categories_api_v2_fin_categories_suggest_get: {
        parameters: {
            query?: {
                op_type?: string;
                amount?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": number[];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_fin_categories_api_v2_fin_categories_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FinCategoryItemFull"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_fin_category_api_v2_fin_categories_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateFinCategoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_category_mandatory_api_v2_fin_categories__category_id__mandatory_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetMandatoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_category_regular_api_v2_fin_categories__category_id__regular_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetMandatoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SetRegularOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_fin_category_api_v2_fin_categories__category_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateFinCategoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_fin_category_api_v2_fin_categories__category_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_fin_category_api_v2_fin_categories__category_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_transactions_api_v2_transactions_get: {
        parameters: {
            query?: {
                operation_type?: string | null;
                wallet_id?: number | null;
                category_id?: number | null;
                exclude_category_ids?: string | null;
                list_id?: number | null;
                date_from?: string | null;
                date_to?: string | null;
                budget_dates?: boolean;
                search?: string | null;
                page?: number;
                per_page?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TransactionsPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_transaction_api_v2_transactions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateTransactionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    aggregate_transactions_api_v2_transactions_aggregate_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AggregateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AggregateResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    suggest_category_api_v2_transactions_suggest_category_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SuggestCategoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SuggestCategoryResult"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_transaction_api_v2_transactions__transaction_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                transaction_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_transaction_api_v2_transactions__transaction_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                transaction_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateTransactionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_plan_api_v2_plan_get: {
        parameters: {
            query?: {
                tab?: string;
                range?: number;
                start_date?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_ui_prefs_api_v2_profile_ui_prefs_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UiPrefsOut"];
                };
            };
        };
    };
    put_ui_prefs_api_v2_profile_ui_prefs_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UiPrefsIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_profile_api_v2_profile_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProfileOut"];
                };
            };
        };
    };
    budget_summary_api_v2_budget_get: {
        parameters: {
            query?: {
                year?: number | null;
                month?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonthBudgetOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    budget_matrix_api_v2_budget_matrix_get: {
        parameters: {
            query?: {
                grain?: string;
                range_count?: number;
                year?: number | null;
                month?: number | null;
                variant_id?: number | null;
                avg_months?: number;
                show_hidden?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BudgetMatrixOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_budget_plan_api_v2_budget_plan_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SaveBudgetPlanRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_budget_plan_split_api_v2_budget_plan_split_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BudgetPlanSplitIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OkOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reorder_categories_api_v2_categories_reorder_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["app__api__v2__budget__ReorderRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_goal_plan_api_v2_budget_goal_plan_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SaveGoalPlanRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    clear_goal_plan_api_v2_budget_goal_plan_delete: {
        parameters: {
            query: {
                goal_id: number;
                year: number;
                month: number;
                variant_id?: number | null;
                plan_type?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    toggle_category_visibility_api_v2_budget_toggle_visibility_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ToggleVisibilityBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    toggle_goal_visibility_api_v2_budget_toggle_goal_visibility_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ToggleGoalVisibilityBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_closures_api_v2_budget_closures_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BudgetClosureOut"][];
                };
            };
        };
    };
    toggle_closure_api_v2_budget_closures_toggle_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ClosureToggleBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    other_breakdown_api_v2_budget_other_breakdown_get: {
        parameters: {
            query: {
                kind: string;
                year: number;
                month: number;
                variant_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OtherBreakdownOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    budget_planned_ops_api_v2_budget_planned_ops_get: {
        parameters: {
            query: {
                category_id: number;
                kind: string;
                /** @description Начало периода, ГГГГ-ММ-ДД */
                start: string;
                /** @description Конец периода (не включая), ГГГГ-ММ-ДД */
                end: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BudgetPlannedOpOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    plan_suggestion_api_v2_budget_plan_suggestion_get: {
        parameters: {
            query: {
                category_id: number;
                kind?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanSuggestionOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_goals_api_v2_goals_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GoalItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_goal_api_v2_goals_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateGoalBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reorder_goals_api_v2_goals_reorder_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["app__api__v2__goals__ReorderItem"][];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_goal_api_v2_goals__goal_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                goal_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateGoalBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_goal_api_v2_goals__goal_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                goal_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    unarchive_goal_api_v2_goals__goal_id__unarchive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                goal_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rebuild_goal_allocations_api_v2_goals_rebuild_allocations_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    goal_month_breakdown_api_v2_goals_saving_plans_breakdown_get: {
        parameters: {
            query: {
                goal_id: number;
                year: number;
                month: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GoalMonthBreakdown"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_saving_plans_api_v2_goals_saving_plans_get: {
        parameters: {
            query?: {
                goal_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SavingPlanItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_saving_plan_api_v2_goals_saving_plans_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SavingPlanBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SavingPlanItem"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_saving_plan_api_v2_goals_saving_plans_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PreviewSavingPlanBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SavingPlanSchedule"] | null;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_saving_plan_api_v2_goals_saving_plans__plan_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_saving_plan_api_v2_goals_saving_plans__plan_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateSavingPlanBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SavingPlanItem"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    continue_saving_plan_api_v2_goals_saving_plans__plan_id__continue_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plan_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ContinuePlanBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SavingPlanItem"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_planned_ops_api_v2_planned_ops_get: {
        parameters: {
            query?: {
                archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlannedOpItem"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_planned_op_api_v2_planned_ops_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlannedOpCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_upcoming_api_v2_planned_ops_upcoming_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UpcomingOccurrence"][];
                };
            };
        };
    };
    update_planned_op_occurrence_api_v2_planned_ops_occurrences__occurrence_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["app__api__v2__planned_ops__UpdateOccurrenceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    skip_occurrence_api_v2_planned_ops_occurrences__occurrence_id__skip_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    mark_occurrence_done_api_v2_planned_ops_occurrences__occurrence_id__done_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                occurrence_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_planned_op_api_v2_planned_ops__template_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                template_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlannedOpUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_planned_op_api_v2_planned_ops__template_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                template_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_planned_op_api_v2_planned_ops__template_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                template_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    analytics_productivity_api_v2_analytics_productivity_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    budget_stats_api_v2_analytics_budget_stats_get: {
        parameters: {
            query?: {
                months?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    savings_report_api_v2_analytics_savings_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    vapid_key_api_v2_push_vapid_key_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VapidKeyOut"];
                };
            };
        };
    };
    push_status_api_v2_push_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PushStatusOut"];
                };
            };
        };
    };
    subscribe_api_v2_push_subscribe_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SubscribeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    unsubscribe_api_v2_push_unsubscribe_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SubscribeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    test_push_api_v2_push_test_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    get_lists_api_v2_lists_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ListCard"][];
                };
            };
        };
    };
    create_list_api_v2_lists_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateListRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_list_api_v2_lists__list_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SharedListOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_list_api_v2_lists__list_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_list_api_v2_lists__list_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateListRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_group_api_v2_lists__list_id__groups_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateGroupRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_group_api_v2_lists_groups__group_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                group_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_group_api_v2_lists_groups__group_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                group_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateGroupRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reorder_groups_api_v2_lists__list_id__groups_reorder_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["app__api__v2__shared_lists__ReorderRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_item_api_v2_lists__list_id__items_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateItemRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_item_api_v2_lists_items__item_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_item_api_v2_lists_items__item_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateItemRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reorder_items_api_v2_lists__list_id__items_reorder_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["app__api__v2__shared_lists__ReorderRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_plan_items_api_v2_lists__list_id__plan_items_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ListPlanItemOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_plan_item_api_v2_lists__list_id__plan_items_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreatePlanItemRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_plan_item_api_v2_lists__list_id__plan_items__item_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
                item_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_plan_item_api_v2_lists__list_id__plan_items__item_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
                item_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdatePlanItemRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_list_summary_api_v2_lists__list_id__summary_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                list_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ListSummaryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_shared_list_api_v2_share__slug__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reserve_item_api_v2_share__slug__items__item_id__reserve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                slug: string;
                item_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReserveRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicListItem"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    serve_image_api_v2_lists_items__item_id__image_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    upload_image_api_v2_lists_items__item_id__image_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_upload_image_api_v2_lists_items__item_id__image_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_image_api_v2_lists_items__item_id__image_delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_openai_config_api_v2_admin_openai_config_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OpenAIConfigResponse"];
                };
            };
        };
    };
    update_openai_config_api_v2_admin_openai_config_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PatchOpenAIKeyRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OpenAIConfigResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    test_openai_connection_api_v2_admin_openai_config_test_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TestConnectionResponse"];
                };
            };
        };
    };
    get_kinopoisk_config_api_v2_admin_kinopoisk_config_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KinopoiskConfigResponse"];
                };
            };
        };
    };
    update_kinopoisk_config_api_v2_admin_kinopoisk_config_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PatchKinopoiskKeyRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KinopoiskConfigResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    search_endpoint_api_v2_search_get: {
        parameters: {
            query: {
                q: string;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SearchOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_counters_api_v2_counters_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CounterOut"][];
                };
            };
        };
    };
    create_counter_api_v2_counters_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateCounterRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CounterOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_counter_api_v2_counters__counter_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                counter_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_counter_api_v2_counters__counter_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                counter_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateCounterRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CounterOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    increment_counter_api_v2_counters__counter_id__increment_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                counter_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CounterOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    decrement_counter_api_v2_counters__counter_id__decrement_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                counter_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CounterOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_or_create_token_api_v2_caldav_token_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenResponse"];
                };
            };
        };
    };
    regenerate_token_api_v2_caldav_token_regenerate_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenResponse"];
                };
            };
        };
    };
    list_documents_api_v2_documents_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_document_api_v2_documents_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DocumentCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_document_api_v2_documents__doc_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                doc_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_document_api_v2_documents__doc_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                doc_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DocumentUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_document_api_v2_documents__doc_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                doc_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_maintenance_api_v2_maintenance_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MaintenanceOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_maintenance_api_v2_maintenance_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MaintenanceCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MaintenanceOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_maintenance_api_v2_maintenance__item_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_maintenance_api_v2_maintenance__item_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MaintenanceUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MaintenanceOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    mark_done_api_v2_maintenance__item_id__done_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MarkDoneBody"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MaintenanceOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_metrics_api_v2_body_metrics_get: {
        parameters: {
            query?: {
                metric_type?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BodyMetricOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_metric_api_v2_body_metrics_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BodyMetricCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BodyMetricOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_metric_api_v2_body_metrics__metric_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                metric_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    lookup_api_v2_media_lookup_get: {
        parameters: {
            query: {
                media_type: string;
                q: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LookupResult"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    kp_premiere_api_v2_media_kp_premiere_get: {
        parameters: {
            query: {
                kp_id: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KpPremiereResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_media_api_v2_media_get: {
        parameters: {
            query?: {
                media_type?: string | null;
                status?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MediaEntryOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_media_api_v2_media_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MediaCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MediaEntryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_media_api_v2_media__entry_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                entry_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_media_api_v2_media__entry_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                entry_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MediaUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MediaEntryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    kp_refresh_api_v2_media__entry_id__kp_refresh_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                entry_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MediaEntryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_categories_api_v2_collection_categories_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CategoryOut"][];
                };
            };
        };
    };
    create_category_api_v2_collection_categories_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CategoryCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CategoryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_category_api_v2_collection_categories__category_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_category_api_v2_collection_categories__category_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CategoryUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CategoryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_items_api_v2_collection_items_get: {
        parameters: {
            query?: {
                category_id?: number | null;
                q?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ItemOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_item_api_v2_collection_items_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ItemCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ItemOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_item_api_v2_collection_items__item_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_item_api_v2_collection_items__item_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ItemUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ItemOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_price_history_api_v2_collection_items__item_id__price_history_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PriceHistoryOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    actualize_prices_api_v2_collection_actualize_prices_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ActualizeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_summary_api_v2_collection_summary_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CollectionSummary"];
                };
            };
        };
    };
    check_presence_api_v2_collection_check_get: {
        parameters: {
            query: {
                q: string;
                category_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    search_pokemon_cards_api_v2_collection_pokemon_cards_search_get: {
        parameters: {
            query: {
                q: string;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PokemonCardOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    parse_text_api_v2_ai_ops_parse_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ParseRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ParseResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    resolve_parse_api_v2_ai_ops__parse_id__resolve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                parse_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResolveRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_history_api_v2_ai_ops_history_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HistoryItem"][];
                };
            };
        };
    };
    list_rules_api_v2_ai_ops_rules_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuleItem"][];
                };
            };
        };
    };
    delete_rule_api_v2_ai_ops_rules__rule_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                rule_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    patch_rule_api_v2_ai_ops_rules__rule_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                rule_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RulePatch"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_bank_refs_api_v2_ai_ops_bank_refs_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BankRefOut"][];
                };
            };
        };
    };
    create_bank_ref_api_v2_ai_ops_bank_refs_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BankRefCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BankRefOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_bank_ref_api_v2_ai_ops_bank_refs__ref_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ref_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_categories_api_v2_cashback_categories_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CashbackCategoryOut"][];
                };
            };
        };
    };
    create_category_api_v2_cashback_categories_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CategoryIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CashbackCategoryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_category_api_v2_cashback_categories__category_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rename_category_api_v2_cashback_categories__category_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                category_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CategoryIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CashbackCategoryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_month_api_v2_cashback_get: {
        parameters: {
            query?: {
                month?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CashbackMonthOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_entry_api_v2_cashback_entries_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EntryIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CashbackEntryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_entry_api_v2_cashback_entries__entry_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                entry_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_entry_api_v2_cashback_entries__entry_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                entry_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EntryPatch"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CashbackEntryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_or_create_token_api_v2_widget_token_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WidgetTokenOut"];
                };
            };
        };
    };
    regenerate_token_api_v2_widget_token_regenerate_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WidgetTokenOut"];
                };
            };
        };
    };
    get_widget_api_v2_widget__kind__get: {
        parameters: {
            query: {
                token: string;
            };
            header?: never;
            path: {
                kind: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WidgetOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    version_api_v2_system_version_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionOut"];
                };
            };
        };
    };
    backup_status_api_v2_system_backup_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BackupStatusOut"];
                };
            };
        };
    };
    recent_errors_api_v2_system_errors_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorsOut"];
                };
            };
        };
    };
    client_error_api_v2_system_client_errors_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ClientErrorIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    csp_report_api_v2_system_csp_report_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    notifications_health_api_v2_system_notifications_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NotifyHealthOut"];
                };
            };
        };
    };
    stats_money_api_v2_stats_money_get: {
        parameters: {
            query?: {
                period?: "week" | "month" | "quarter" | "year";
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MoneyStatsOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stats_money_breakdown_api_v2_stats_money_breakdown_get: {
        parameters: {
            query: {
                metric: string;
                key?: string | null;
                kind?: ("INCOME" | "EXPENSE") | null;
                own?: boolean;
                period?: "week" | "month" | "quarter" | "year";
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MoneyBreakdownOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stats_tasks_api_v2_stats_tasks_get: {
        parameters: {
            query?: {
                period?: "week" | "month" | "quarter" | "year";
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskStatsOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stats_events_api_v2_stats_events_get: {
        parameters: {
            query?: {
                period?: "week" | "month" | "quarter" | "year";
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventStatsOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stats_habits_api_v2_stats_habits_get: {
        parameters: {
            query?: {
                period?: "week" | "month" | "quarter" | "year";
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HabitStatsOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
