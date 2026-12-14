const byId = id => document.getElementById(id);
const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const money = cents => dollars.format(cents / 100);
const plan = result => result.objective.optimized;
const policyNames = {
  no_action: 'No action',
  greedy: 'Earliest-deadline transfer',
  optimized: 'Optimized plan',
};
const forecastMethods = {
  validation_prevalence: 'Prevalence baseline',
  recent_delay_rate: 'Recent delay rate',
  recent_disruption_count: 'Recent disruption count',
  frozen_xgboost: 'Frozen XGBoost',
};
const count = new Intl.NumberFormat('en-US');

function element(tag, content = '', className = '') {
  const node = document.createElement(tag);
  if (content) node.textContent = content;
  if (className) node.className = className;
  return node;
}

function renderNetwork(scenario, result) {
  const stages = [
    ['Disrupted supplier', [scenario.supplier_id]],
    ['Components', result.exposure.components],
    ['Products', result.exposure.products],
    ['Factories', result.exposure.factories],
    ['At-risk orders', result.order_ids],
  ];
  byId('network-stages').replaceChildren(...stages.map(([label, ids]) => {
    const item = element('li');
    item.append(element('span', label), element('strong', String(ids.length)), element('small', ids.join(', ') || 'None'));
    return item;
  }));
}

function renderBars(list, rows, max, format) {
  list.replaceChildren(...rows.map(({ label, value, highlight }) => {
    const line = element('li', '', highlight ? 'chart-row highlight' : 'chart-row');
    const track = element('div', '', 'bar');
    track.setAttribute('aria-hidden', 'true');
    const fill = element('i');
    fill.style.width = `${value / max * 100}%`;
    track.append(fill);
    line.append(element('span', label), element('strong', format(value)), track);
    return line;
  }));
}

function renderPolicyChart(id, objective, policies, metric) {
  const rows = policies.map(key => ({
    label: policyNames[key],
    value: objective[key][metric],
    highlight: key === 'optimized',
  }));
  renderBars(byId(id), rows, Math.max(1, ...rows.map(row => row.value)),
    metric === 'cost_cents' ? money : value => count.format(value));
}

function renderPolicies(objective) {
  const metric = document.querySelector('input[name="policy-metric"]:checked').value;
  renderPolicyChart('policies', objective, Object.keys(policyNames), metric);
}

function renderActions(result, list, unresolved) {
  const actions = [
    ...result.transfers.map(action => [
      `Transfer ${action.units} units for ${action.order}`,
      `From ${action.origin} to ${action.destination}. Arrives ${action.arrives}.`,
    ]),
    ...result.production.map(action => [
      `Produce for ${action.order} at ${action.factory}`,
      `Starts ${action.starts}. Arrives ${action.arrives}.`,
    ]),
    ...result.procurement.map(action => [
      `Procure ${action.units} units of ${action.component}`,
      `Supplier ${action.supplier}. Reserved ${action.reserved}.`,
    ]),
  ];
  list.replaceChildren(...actions.map(([label, detail]) => {
    const item = element('li');
    item.append(element('strong', label), element('span', detail));
    return item;
  }));
  if (!actions.length) list.append(element('li', 'No recovery action selected.'));
  unresolved.textContent = result.unresolved_order_ids.length
    ? `Orders still at risk include ${result.unresolved_order_ids.join(', ')}.`
    : 'All at-risk orders have a recovery path.';
}

function renderComparison(initial, event) {
  const revised = event?.revised;
  const rows = [
    ['Orders protected', plan(initial).protected, revised && plan(revised).protected],
    ['Orders unresolved', plan(initial).unresolved, revised && plan(revised).unresolved],
    ['Modeled cost', money(plan(initial).cost_cents), revised && money(plan(revised).cost_cents)],
    ['Plan audit', auditLabel(initial), revised && auditLabel(revised)],
  ];
  byId('comparison').replaceChildren(...rows.map(([label, before, after]) => {
    const row = element('tr');
    const title = element('th', label);
    title.scope = 'row';
    row.append(title, element('td', String(before)), element('td', String(after ?? 'Pending')));
    return row;
  }));
  const detail = byId('event-detail');
  detail.textContent = event
    ? `Available stock went from ${event.available_before} to ${event.available_after} units. ${event.old_plan_valid ? 'The initial plan remains feasible.' : `The initial plan failed its audit (${event.reason}).`}`
    : 'Apply a stock loss to see the inventory change and feasibility audit.';
  if (event) detail.dataset.audit = event.old_plan_valid ? 'passed' : 'failed';
  else delete detail.dataset.audit;
  byId('revised-details').hidden = !revised;
  byId('revised-details').open = false;
  if (revised) renderActions(revised, byId('revised-actions'), byId('revised-unresolved'));
}

function auditLabel(result) {
  return result.audit === 'PASSED' ? 'Passed' : result.audit;
}

function renderCase({ label, scenario, initial, events }) {
  byId('preview-case').textContent = label;
  renderPolicyChart('preview-policies', initial.objective, ['no_action', 'optimized'], 'cost_cents');
  byId('assumptions').replaceChildren(...[
    `${scenario.assumed_delay_days}-day assumed delay`,
    `${Number(scenario.daily_penalty_rate) * 100}% daily penalty`,
    `${initial.capacity_shortfall.additional_shortfall_units} additional units short in capacity screen`,
  ].map(value => element('li', value)));
  renderNetwork(scenario, initial);
  byId('exposed').textContent = initial.order_ids.length;
  byId('protected').textContent = plan(initial).protected;
  byId('unresolved').textContent = `${plan(initial).unresolved} unresolved`;
  byId('objective').textContent = money(plan(initial).cost_cents);
  byId('cost-delta').textContent = `${money(initial.objective.no_action.cost_cents - plan(initial).cost_cents)} below no action`;
  byId('audit').textContent = `Plan audit ${auditLabel(initial).toLowerCase()}`;
  byId('candidate-count').textContent = `The solver screened ${initial.candidate_count} candidate actions. The result was ${initial.status.toLowerCase()}.`;
  renderPolicies(initial.objective);
  renderActions(initial, byId('actions'), byId('unresolved-ids'));
  byId('event-select').replaceChildren(...events.map(event => {
    const option = element('option', event.label);
    option.value = event.id;
    return option;
  }));
  renderComparison(initial);
}

async function loadJson(path) {
  const response = await fetch(new URL(path, import.meta.url));
  if (!response.ok) throw new Error(`Data returned HTTP ${response.status}`);
  return response.json();
}

async function startReplay() {
  const status = byId('status');
  status.textContent = 'Loading verified scenarios…';
  status.hidden = false;
  try {
    const report = await loadJson('../demo/results.json');
    if (report.schema_version !== 1 || !Array.isArray(report.cases) || !report.cases.length) {
      throw new Error('Unexpected demo data format');
    }
    let currentCase = report.cases[0];
    const snapshot = element('time', report.snapshot);
    snapshot.dateTime = report.snapshot;
    byId('snapshot').replaceChildren('Inventory snapshot ', snapshot);
    byId('scenarios').replaceChildren(...report.cases.map((scenario, index) => {
      const item = element('div', '', 'scenario');
      const input = element('input');
      input.type = 'radio';
      input.name = 'scenario';
      input.id = `case-${scenario.id}`;
      input.checked = index === 0;
      const label = element('label');
      label.htmlFor = input.id;
      const { duration_days: days, capacity_loss_percent: loss } = scenario.scenario;
      label.append(
        element('strong', scenario.label),
        element('span', `${loss}% capacity loss for ${days} days`, 'scenario-spec'),
        element('span', scenario.description, 'scenario-description'),
      );
      input.addEventListener('change', () => {
        currentCase = scenario;
        renderCase(currentCase);
        byId('scenario-announcement').textContent = `${scenario.label} selected.`;
      });
      item.append(input, label);
      return item;
    }));
    byId('policy-metric').addEventListener('change', () => renderPolicies(currentCase.initial.objective));
    byId('event-select').addEventListener('change', () => renderComparison(currentCase.initial));
    byId('apply-event').addEventListener('click', () => {
      const event = currentCase.events.find(choice => choice.id === byId('event-select').value);
      if (!event) return;
      renderComparison(currentCase.initial, event);
      byId('scenario-announcement').textContent = `Replan ready. ${plan(event.revised).protected} orders protected. ${money(plan(event.revised).cost_cents)} modeled cost.`;
    });
    renderCase(currentCase);
    const announcement = element('p', '', 'visually-hidden');
    announcement.id = 'scenario-announcement';
    announcement.setAttribute('role', 'status');
    byId('dashboard').before(announcement);
    byId('dashboard').hidden = false;
    byId('scenario-preview').hidden = false;
    byId('snapshot').hidden = false;
    status.hidden = true;
    const target = byId(location.hash.slice(1));
    if (target && byId('dashboard').contains(target)) target.scrollIntoView({ behavior: 'instant' });
  } catch {
    status.classList.add('error');
    const link = element('a', 'Open the saved results');
    link.href = 'demo/results.json';
    status.replaceChildren('The scenario results could not be loaded. ', link, '.');
  }
}

async function startForecast() {
  const status = byId('forecast-status');
  status.textContent = 'Loading forecast comparison…';
  status.hidden = false;
  try {
    const report = await loadJson('../data/forecast_baselines_v2.json');
    const methods = Object.entries(forecastMethods);
    const metrics = ['average_precision', 'roc_auc'];
    if (!methods.every(([key]) => metrics.every(metric => Number.isFinite(report.methods?.[key]?.[metric])))) {
      throw new Error('Unexpected forecast data format');
    }
    const render = () => {
      const metric = document.querySelector('input[name="forecast-metric"]:checked').value;
      const rows = methods.map(([key, label]) => ({
        label,
        value: report.methods[key][metric],
        highlight: key === 'frozen_xgboost',
      }));
      const max = metric === 'roc_auc' ? 1 : Math.ceil(Math.max(.05, ...rows.map(row => row.value)) * 20) / 20;
      renderBars(byId('forecast-bars'), rows, max, value => value.toFixed(3));
      byId('forecast-scale').textContent = `Bar scale 0–${max.toFixed(2)}`;
    };
    byId('forecast-sample').textContent = `${count.format(report.test_rows)} supplier-day observations with ${count.format(report.positives)} positive outcomes.`;
    byId('forecast-metric').addEventListener('change', render);
    render();
    byId('forecast-chart').hidden = false;
    status.hidden = true;
  } catch {
    status.classList.add('error');
    status.textContent = 'The forecast comparison could not be loaded. Open the baseline metrics below.';
  }
}

startReplay();
startForecast();
