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
const costNames = {
  finished_stock_transport_cents: 'Stock transfer transport',
  procurement_material_cents: 'Purchased materials',
  inbound_transport_cents: 'Inbound transport',
  conversion_operating_cents: 'Production operations',
  conversion_labor_cents: 'Production labor',
  finished_product_transport_cents: 'Delivery from factory',
  remaining_penalty_cents: 'Remaining order penalties',
  unresolved_service_cents: 'Unresolved service cost',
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

function renderPolicies(objective) {
  const metric = document.querySelector('input[name="policy-metric"]:checked').value;
  const rows = Object.entries(policyNames).map(([key, label]) => ({
    label,
    value: objective[key][metric],
    highlight: key === 'optimized',
  }));
  renderBars(byId('policies'), rows, Math.max(1, ...rows.map(row => row.value)),
    metric === 'cost_cents' ? money : value => count.format(value));
}

function transferLabel(action) {
  return `Transfer ${action.units} units for ${action.order}`;
}

function transferRoute(action) {
  return `From ${action.origin} to ${action.destination}. Arrives ${action.arrives}.`;
}

function renderActions(result, list, unresolved) {
  const actions = [
    ...result.transfers.map(action => [transferLabel(action), transferRoute(action)]),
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

function tableRow(label, before, after) {
  const row = element('tr');
  const title = element('th', label);
  title.scope = 'row';
  row.append(title, element('td', String(before)), element('td', String(after ?? 'Pending')));
  return row;
}

function protectedSummary(result) {
  return `${plan(result).protected} of ${result.order_ids.length} orders protected`;
}

function introductoryEvent(events) {
  return events.find(event => event.id === 'severe') ?? events.at(-1);
}

function renderPreview(initial, events, event) {
  const revised = event?.revised;
  byId('preview-pending').hidden = Boolean(event);
  byId('preview-revised').hidden = !event;
  byId('preview-details').hidden = !event;
  byId('preview-policies-link').hidden = Boolean(event);
  const button = byId('preview-replay');
  const example = introductoryEvent(events);
  button.disabled = !example;
  button.textContent = event ? 'Reset replay' : 'Replay stock loss';
  byId('preview-event').textContent = event
    ? `Stock fell from ${event.available_before} to ${event.available_after} units. ${coverageChange(initial, revised)}`
    : example ? `${example.label} before the initial plan is executed.` : 'No stock-loss event is available for this scenario.';
  if (revised) {
    byId('preview-revised-cost').textContent = money(plan(revised).cost_cents);
    byId('preview-revised-orders').textContent = protectedSummary(revised);
  }
}

function coverageChange(initial, revised) {
  const lost = revised.unresolved_order_ids.filter(order => !initial.unresolved_order_ids.includes(order));
  if (lost.length > 0) {
    return `${lost.length === 1 ? 'Order' : 'Orders'} ${lost.join(', ')} lost coverage.`;
  }
  return revised.unresolved_order_ids.length
    ? `Orders still at risk include ${revised.unresolved_order_ids.join(', ')}.`
    : 'Every at-risk order still has a recovery path.';
}

function renderReplayEvidence(initial, revised, event) {
  const warehouse = /\bfrom (\S+)$/.exec(event.label)?.[1];
  const reservedUnits = initial.transfers
    .filter(transfer => transfer.origin === warehouse)
    .reduce((units, transfer) => units + transfer.units, 0);
  const stockExplanation = warehouse && initial.exposure.products.length === 1 && reservedUnits > event.available_after
    ? ` The initial transfers needed ${reservedUnits} units from ${warehouse} in total.`
    : '';
  const location = warehouse ? ` at ${warehouse}` : '';
  byId('replay-stock').textContent = `Available stock${location} fell from ${event.available_before} to ${event.available_after} units.${stockExplanation}`;
  byId('replay-coverage').textContent = coverageChange(initial, revised);
  byId('original-audit-finding').hidden = !event.reason;
  byId('original-audit-finding').open = false;
  byId('original-audit-reason').textContent = event.reason ?? '';

  const transferKey = ({ order, origin, destination, units, arrives }) =>
    JSON.stringify([order, origin, destination, units, arrives]);
  const revisedTransfers = new Set(revised.transfers.map(transferKey));
  const removed = initial.transfers.filter(transfer => !revisedTransfers.has(transferKey(transfer)));
  byId('removed-transfer-details').hidden = removed.length === 0;
  byId('removed-transfers').replaceChildren(...removed.map(transfer => {
    const item = element('li');
    item.append(element('strong', transferLabel(transfer)), element('span', transferRoute(transfer)));
    return item;
  }));

  const before = initial.cost_breakdown_cents;
  const after = revised.cost_breakdown_cents;
  const costKeys = new Set([...Object.keys(before), ...Object.keys(after)]);
  byId('cost-breakdown').replaceChildren(...[...costKeys]
    .filter(key => before[key] || after[key])
    .map(key => tableRow(costNames[key] ?? key.replace(/_cents$/, '').replaceAll('_', ' '),
      money(before[key] ?? 0), money(after[key] ?? 0))));
  byId('cost-original-total').textContent = money(plan(initial).cost_cents);
  byId('cost-revised-total').textContent = money(plan(revised).cost_cents);
}

function renderComparison(initial, event) {
  const revised = event?.revised;
  const rows = [
    ['Orders protected', plan(initial).protected, revised && plan(revised).protected],
    ['Orders unresolved', plan(initial).unresolved, revised && plan(revised).unresolved],
    ['Modeled cost', money(plan(initial).cost_cents), revised && money(plan(revised).cost_cents)],
    ['Plan audit', auditLabel(initial), revised && auditLabel(revised)],
  ];
  byId('comparison').replaceChildren(...rows.map(([label, before, after]) => tableRow(label, before, after)));
  const detail = byId('event-detail');
  detail.textContent = event
    ? `Available stock went from ${event.available_before} to ${event.available_after} units. With the updated stock, the initial plan ${event.old_plan_valid ? 'remains feasible' : 'failed its audit'}.`
    : 'Apply a stock loss to see the inventory change and feasibility audit.';
  if (event) detail.dataset.audit = event.old_plan_valid ? 'passed' : 'failed';
  else delete detail.dataset.audit;
  byId('revised-details').hidden = !revised;
  byId('revised-details').open = false;
  byId('event-outcome').hidden = !revised;
  byId('replay-evidence').hidden = !revised;
  if (revised) {
    byId('event-cost').textContent = money(plan(revised).cost_cents);
    byId('event-orders').textContent = `${plan(revised).protected} of ${revised.order_ids.length}`;
    byId('event-audit').textContent = auditLabel(revised);
    renderActions(revised, byId('revised-actions'), byId('revised-unresolved'));
    renderReplayEvidence(initial, revised, event);
  }
}

function auditLabel(result) {
  return result.audit === 'PASSED' ? 'Passed' : result.audit;
}

function renderCase({ label, scenario, initial, events }) {
  byId('preview-case').textContent = label;
  byId('preview-initial-cost').textContent = money(plan(initial).cost_cents);
  byId('preview-initial-orders').textContent = protectedSummary(initial);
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
  byId('event-select').disabled = events.length === 0;
  byId('apply-event').disabled = events.length === 0;
  byId('event-select').replaceChildren(...events.map(event => {
    const option = element('option', event.label);
    option.value = event.id;
    return option;
  }));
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
    let appliedEvent;
    const announce = message => { byId('scenario-announcement').textContent = message; };
    const updateReplay = event => {
      appliedEvent = event;
      if (event) byId('event-select').value = event.id;
      renderPreview(currentCase.initial, currentCase.events, event);
      renderComparison(currentCase.initial, event);
    };
    const applyEvent = event => {
      if (!event) return;
      updateReplay(event);
      const revised = event.revised;
      announce(`Revised plan. ${protectedSummary(revised)}. ${money(plan(revised).cost_cents)} modeled cost. ${coverageChange(currentCase.initial, revised)}`);
    };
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
        updateReplay();
        announce(`${scenario.label} selected.`);
      });
      item.append(input, label);
      return item;
    }));
    byId('policy-metric').addEventListener('change', () => renderPolicies(currentCase.initial.objective));
    byId('event-select').addEventListener('change', () => {
      updateReplay();
      announce('Warehouse event selected. Apply stock loss to compare plans.');
    });
    byId('apply-event').addEventListener('click', () => {
      applyEvent(currentCase.events.find(choice => choice.id === byId('event-select').value));
    });
    byId('preview-replay').addEventListener('click', () => {
      if (appliedEvent) {
        updateReplay();
        announce('Replay reset to the initial recovery plan.');
        return;
      }
      applyEvent(introductoryEvent(currentCase.events));
    });
    renderCase(currentCase);
    updateReplay();
    const announcement = element('p', '', 'visually-hidden');
    announcement.id = 'scenario-announcement';
    announcement.setAttribute('role', 'status');
    byId('dashboard').before(announcement);
    document.querySelectorAll('[data-lab-target]').forEach(link => {
      link.href = `#${link.dataset.labTarget}`;
    });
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
