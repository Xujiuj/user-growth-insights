frappe.pages["user-growth-dashboard"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("客户服务增长看板"),
        single_column: true,
    });
    $(wrapper).addClass("ugi-dashboard-wrapper");

    page.ugi_state = {
        environment: "demo",
        metric_version: "v1",
        last_payload: null,
        is_polling: true,
        poll_timer: null,
    };

    page.set_primary_action(__("刷新"), () => load_dashboard(page, { manual: true }), "refresh");
    build_shell(page);
    bind_actions(page);
    load_dashboard(page);

    page.ugi_state.poll_timer = window.setInterval(() => {
        if (page.ugi_state.is_polling) {
            load_dashboard(page);
        }
    }, 60000);

    $(wrapper).on("remove", () => {
        if (page.ugi_state.poll_timer) {
            window.clearInterval(page.ugi_state.poll_timer);
        }
    });
};

function build_shell(page) {
    $(page.body).html(get_dashboard_html());
}

function get_dashboard_html() {
    return `
        <div class="ugi-screen ugi-screen-desk">
            <div class="ugi-noise" aria-hidden="true"></div>
            <header class="ugi-status-island motion-enter" style="--i:0">
                <div>
                    <span class="ugi-kicker">增长运营工作台</span>
                    <h1>客户服务增长看板</h1>
                </div>
                <div class="ugi-status-meta">
                    <span data-field="range">近 12 个月</span>
                    <span data-field="environment">经营样本</span>
                    <span data-field="health" role="status" aria-live="polite">同步中</span>
                    <button class="ugi-action" data-action="open-report" type="button">月度报表</button>
                    <button class="ugi-action" data-action="open-records" type="button">服务明细</button>
                    <button class="ugi-action" data-action="open-public" type="button">投屏页</button>
                    <button class="ugi-action" data-action="fullscreen" type="button" aria-label="进入或退出全屏">全屏</button>
                </div>
            </header>

            <main class="ugi-layout">
                <section class="ugi-panel ugi-kpi-panel motion-enter" style="--i:1">
                    <div class="ugi-section-head">
                        <span>运营概览</span>
                        <small data-field="last_updated">--</small>
                    </div>
                    <div class="ugi-kpi-grid">
                        ${metric_item("current_customers", "在服客户", "0")}
                        ${metric_item("total_new", "新增服务", "0")}
                        ${metric_item("total_churn", "流失服务", "0")}
                        ${metric_item("net_mrr", "净 MRR", "¥0")}
                    </div>
                </section>

                <section class="ugi-panel ugi-trend-panel motion-enter" style="--i:2">
                    <div class="ugi-section-head">
                        <span>增长趋势</span>
                        <small>月度新增与流失对比</small>
                    </div>
                    <div class="ugi-chart-viewport">
                        <div class="ugi-pulse-bars" data-field="trend"></div>
                    </div>
                </section>

                <section class="ugi-panel ugi-risk-panel motion-enter ugi-side-panel" style="--i:3">
                    <div class="ugi-section-head">
                        <span>关注事项</span>
                        <small>需要运营跟进的变化</small>
                    </div>
                    <div class="ugi-risk-list" data-field="risks"></div>
                </section>

                <section class="ugi-panel ugi-map-panel motion-enter ugi-side-panel" style="--i:4">
                    <div class="ugi-section-head">
                        <span>城市分布</span>
                        <small>净增长热度</small>
                    </div>
                    <div class="ugi-region-map" data-field="city_map"></div>
                </section>

                <section class="ugi-panel ugi-region-panel motion-enter ugi-side-panel" style="--i:5">
                    <div class="ugi-section-head">
                        <span>区域表现</span>
                        <small>净增长</small>
                    </div>
                    <div class="ugi-bars" data-field="regions"></div>
                </section>

                <section class="ugi-panel ugi-mix-panel motion-enter ugi-side-panel" style="--i:6">
                    <div class="ugi-section-head">
                        <span>套餐结构</span>
                        <small>净 MRR 占比</small>
                    </div>
                    <div class="ugi-donut-wrap">
                        <div class="ugi-donut" data-field="plan_donut"></div>
                        <div class="ugi-donut-list" data-field="plan_mix"></div>
                    </div>
                </section>

                <section class="ugi-panel ugi-channel-panel motion-enter ugi-side-panel" style="--i:7">
                    <div class="ugi-section-head">
                        <span>渠道效率</span>
                        <small>新增服务</small>
                    </div>
                    <div class="ugi-bars" data-field="channels"></div>
                </section>

                <section class="ugi-panel ugi-operations-panel motion-enter" style="--i:8">
                    <div class="ugi-section-head">
                        <span>流失归因</span>
                        <small>集中度分析</small>
                    </div>
                    <div class="ugi-bars" data-field="loss_reasons"></div>
                </section>
            </main>
        </div>`;
}

function metric_item(field, label, value) {
    return `
        <div class="ugi-metric">
            <span>${frappe.utils.escape_html(label)}</span>
            <strong data-field="${field}">${frappe.utils.escape_html(value)}</strong>
        </div>`;
}

function bind_actions(page) {
    const $body = $(page.body);

    $body.on("click", '[data-action="open-report"]', function () {
        frappe.set_route("query-report", "User Growth Report");
    });

    $body.on("click", '[data-action="open-records"]', function () {
        frappe.set_route("List", "User Service Lifecycle");
    });

    $body.on("click", '[data-action="open-public"]', function () {
        window.open("/growth-dashboard", "_blank", "noopener");
    });

    $body.on("click", '[data-action="fullscreen"]', function () {
        const target = $body.find(".ugi-screen").get(0);
        if (!document.fullscreenElement && target?.requestFullscreen) {
            target.requestFullscreen();
        } else if (document.exitFullscreen) {
            document.exitFullscreen();
        }
    });
}

function load_dashboard(page, options = {}) {
    const $screen = $(page.body).find(".ugi-screen");
    $screen.addClass("is-syncing");
    set_health(page, options.manual ? "正在刷新" : "同步中");

    frappe.call({
        method: "user_growth_insights.user_growth_insights.page.user_growth_dashboard.user_growth_dashboard.get_dashboard_data",
        args: {
            environment: page.ugi_state.environment,
            metric_version: page.ugi_state.metric_version,
        },
        freeze: false,
        callback: (response) => {
            const payload = response.message || {};
            page.ugi_state.last_payload = payload;
            render_dashboard(page, payload);
            $screen.removeClass("is-syncing");
        },
        error: () => {
            $screen.removeClass("is-syncing");
            set_health(page, "刷新失败");
            render_error(page);
        },
    });
}

function render_dashboard(page, data) {
    const $body = $(page.body);
    const metrics = data.metrics || {};
    const range = data.range || {};
    const status = data.status || {};

    $body.find('[data-field="range"]').text(`${range.from_date || "--"} 至 ${range.to_date || "--"}`);
    $body.find('[data-field="environment"]').text(format_environment(data.environment || "demo"));
    $body.find('[data-field="last_updated"]').text(`最近更新 ${format_time(data.last_updated)}`);

    const healthLabel = status.state === "empty" ? "暂无记录" : "已同步";
    set_health(page, healthLabel);

    set_metric($body, "current_customers", format_number(metrics.current_customers));
    set_metric($body, "total_new", format_number(metrics.total_new, true));
    set_metric($body, "total_churn", format_number(metrics.total_churn));
    set_metric($body, "net_mrr", format_currency(metrics.net_mrr));

    render_trend($body, data.trend || []);
    // 暂时使用 regions 数据填充城市分布（如果 cities 为空）
    const cityData = (data.breakdowns?.cities && data.breakdowns.cities.length > 0)
        ? data.breakdowns.cities
        : data.breakdowns?.regions || [];
    render_region_map($body.find('[data-field="city_map"]'), cityData);
    render_bars($body.find('[data-field="regions"]'), data.breakdowns?.regions || [], "net");
    render_bars($body.find('[data-field="channels"]'), data.breakdowns?.channels || [], "new");
    render_plan_mix($body, data.breakdowns?.plans || []);
    render_risks($body.find('[data-field="risks"]'), data.risks || []);
    render_bars($body.find('[data-field="loss_reasons"]'), data.breakdowns?.loss_reasons || [], "value");
}

function set_metric($body, field, value) {
    const $node = $body.find(`[data-field="${field}"]`);
    $node.addClass("is-updating").text(value);
    window.setTimeout(() => $node.removeClass("is-updating"), 240);
}

function set_health(page, label) {
    $(page.body).find('[data-field="health"]').text(label);
}

function render_trend($body, trend) {
    if (!trend || trend.length === 0) {
        $body.find('[data-field="trend"]').html(empty_state("还没有足够的趋势记录"));
        return;
    }

    const visible_trend = trend.slice(-12);
    const max = Math.max(...visible_trend.map((item) => Math.max(item.new || 0, item.churn || 0, Math.abs(item.net || 0))), 1);
    const html = visible_trend.map((item, index) => {
        const newHeight = Math.max(((item.new || 0) / max) * 46, 3);
        const churnHeight = Math.max(((item.churn || 0) / max) * 46, 3);
        const netClass = (item.net || 0) >= 0 ? "is-positive" : "is-negative";
        const month = item.month || "--";
        const title = `${month}：新增 ${format_number(item.new || 0)}，流失 ${format_number(item.churn || 0)}，净变化 ${format_number(item.net || 0, true)}`;
        return `
            <div class="ugi-pulse" style="--i:${index}" title="${frappe.utils.escape_html(title)}">
                <div class="ugi-pulse-axis">
                    <span class="ugi-pulse-new" style="height:${newHeight}%"></span>
                    <span class="ugi-pulse-churn" style="height:${churnHeight}%"></span>
                </div>
                <strong class="${netClass}">${format_number(item.net || 0, true)}</strong>
                <small>${month.length > 5 ? month.slice(5) : month}</small>
            </div>`;
    }).join("");
    $body.find('[data-field="trend"]').html(html || empty_state("还没有足够的趋势记录"));
}

function render_region_map($target, items) {
    const max = Math.max(...items.map((item) => Math.abs(Number(item.net || 0))), 1);
    $target.html(items.slice(0, 6).map((item, index) => {
        const value = Number(item.net || 0);
        const size = 42 + Math.abs(value) / max * 42;
        return `
            <div class="ugi-region-bubble ${value < 0 ? "is-negative" : ""}" style="--i:${index}; --size:${size}px">
                <strong>${frappe.utils.escape_html(item.name || "--")}</strong>
                <span>${format_number(value, true)}</span>
            </div>`;
    }).join("") || empty_state("还没有城市分布数据"));
}

function render_bars($target, items, field) {
    const max = Math.max(...items.map((item) => Math.abs(Number(item[field] || 0))), 1);
    $target.html(items.slice(0, 6).map((item, index) => {
        const value = Number(item[field] || 0);
        const width = Math.max(Math.abs(value) / max * 100, 4);
        return `
            <div class="ugi-bar-row" style="--i:${index}">
                <span>${frappe.utils.escape_html(item.name || "--")}</span>
                <div><i class="${value < 0 ? "is-negative" : ""}" style="width:${width}%"></i></div>
                <em>${format_number(value, true)}</em>
            </div>`;
    }).join("") || empty_state("还没有区域维度记录"));
}

function render_rank($target, items, field, formatter) {
    $target.html(items.slice(0, 6).map((item, index) => `
        <div class="ugi-rank" style="--i:${index}">
            <span>${String(index + 1).padStart(2, "0")}</span>
            <strong>${frappe.utils.escape_html(item.name || "--")}</strong>
            <em>${formatter(Number(item[field] || 0), true)}</em>
        </div>`).join("") || empty_state("暂无可展示记录"));
}

function render_plan_mix($body, items) {
    const positives = items.slice(0, 4).map((item) => ({ ...item, value: Math.max(Number(item.net_mrr || 0), 0) }));
    const total = positives.reduce((sum, item) => sum + item.value, 0) || 1;
    const colors = ["#d97706", "#f59e0b", "#fbbf24", "#fcd34d"];
    let offset = 0;
    const stops = positives.map((item, index) => {
        const start = offset;
        const pct = item.value / total * 100;
        offset += pct;
        return `${colors[index % colors.length]} ${start}% ${offset}%`;
    }).join(", ");
    const leader = positives[0] || {};
    const leaderPct = ((leader.value || 0) / total) * 100;
    const $donut = $body.find('[data-field="plan_donut"]');
    $donut.css("--donut", stops || "#e5eaf2 0 100%");
    $donut.html(`
        <strong>${frappe.utils.escape_html(leader.name || "--")}</strong>
        <span>${leaderPct.toFixed(0)}%</span>
        <small>主力套餐</small>`);
    $body.find('[data-field="plan_mix"]').html(positives.map((item, index) => {
        const pct = item.value / total * 100;
        const color = colors[index % colors.length];
        return `
            <div class="ugi-mix-row" style="--color:${color}; --share:${pct.toFixed(2)}%; --i:${index}">
                <i></i>
                <div>
                    <span>${frappe.utils.escape_html(item.name || "--")}</span>
                    <b>${format_currency(item.value || 0)}</b>
                    <div class="ugi-mix-track"><em></em></div>
                </div>
                <strong>${pct.toFixed(0)}%</strong>
            </div>`;
    }).join("") || empty_state("暂无套餐结构数据"));
}

function render_risks($target, risks) {
    $target.html(risks.map((risk, index) => `
        <article class="ugi-risk is-${risk.level || "warning"}" style="--i:${index}">
            <strong>${frappe.utils.escape_html(risk.title || "关注事项")}</strong>
            <p>${frappe.utils.escape_html(risk.detail || "")}</p>
            <small>${frappe.utils.escape_html(risk.action || "")}</small>
        </article>`).join("") || empty_state("目前没有需要特别处理的事项"));
}

function render_events($target, events) {
    $target.html(events.map((event, index) => `
        <div class="ugi-event is-${is_churn_event(event.event_type) ? "churn" : "new"}" style="--i:${index}">
            <span>${frappe.utils.escape_html(String(event.event_date || "--"))}</span>
            <strong>${frappe.utils.escape_html(event.customer_name || "--")}</strong>
            <em>${frappe.utils.escape_html(event.event_type_label || format_event_type(event.event_type) || "--")}</em>
            <small>${frappe.utils.escape_html(`${event.region || "--"} / ${event.plan || "--"} / ${format_currency(event.mrr)}`)}</small>
        </div>`).join("") || empty_state("还没有服务变更记录"));
}

function render_error(page) {
    const $events = $(page.body).find('[data-field="events"]');
    $events.prepend(`
        <div class="ugi-inline-error">
            数据刷新没有成功，当前看板保留最近一次可用结果。
        </div>`);
}

function empty_state(text) {
    return `<div class="ugi-empty">${frappe.utils.escape_html(text)}</div>`;
}

function format_number(value, signed = false) {
    const number = Number(value || 0);
    const prefix = signed && number > 0 ? "+" : "";
    return `${prefix}${number.toLocaleString("zh-CN", { maximumFractionDigits: 1 })}`;
}

function format_currency(value) {
    const number = Number(value || 0);
    const prefix = number > 0 ? "+" : number < 0 ? "-" : "";
    return `${prefix}¥${Math.abs(number).toLocaleString("zh-CN", { maximumFractionDigits: 0 })}`;
}

function format_time(value) {
    if (!value) {
        return "--";
    }
    return String(value).slice(0, 19);
}

function format_environment(value) {
    return {
        demo: "经营样本",
        production: "生产数据",
        test: "测试数据",
    }[value] || value;
}

function format_event_type(value) {
    return {
        Activation: "开通",
        Churn: "流失",
        Reactivation: "重新开通",
        Renewal: "续约",
        Upgrade: "升级",
        Downgrade: "降级",
    }[value] || value;
}

function is_churn_event(value) {
    return ["Churn", "Downgrade", "流失", "降级"].includes(value);
}
