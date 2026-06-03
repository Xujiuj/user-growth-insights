frappe.ui.form.on("User Service Lifecycle", {
    refresh(frm) {
        frm.page.set_title(__("客户服务生命周期"));
        toggle_loss_reason(frm);
        frm.add_custom_button(__("返回看板"), () => {
            frappe.set_route("user-growth-dashboard");
        });
        frm.add_custom_button(__("月度报表"), () => {
            frappe.set_route("query-report", "User Growth Report");
        });
    },

    event_type(frm) {
        toggle_loss_reason(frm);
        if (!is_churn_event(frm.doc.event_type)) {
            frm.set_value("loss_reason", "");
        }
    },
});

function is_churn_event(event_type) {
    return ["Churn", "Downgrade", "流失", "降级"].includes(event_type);
}

function toggle_loss_reason(frm) {
    const should_show = is_churn_event(frm.doc.event_type);
    frm.toggle_reqd("loss_reason", should_show);
    frm.toggle_display("loss_reason", should_show);
}

frappe.listview_settings["User Service Lifecycle"] = {
    onload(listview) {
        listview.page.set_title(__("客户服务生命周期"));
        listview.page.add_inner_button(__("返回看板"), () => {
            frappe.set_route("user-growth-dashboard");
        });
        listview.page.add_inner_button(__("月度报表"), () => {
            frappe.set_route("query-report", "User Growth Report");
        });
    },
};
