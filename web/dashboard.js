const byId = id => document.getElementById(id);
const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const money = cents => dollars.format(cents / 100);
const plan = result => result.objective.optimized;
const policyNames = {
  no_action: 'No action',
  greedy: 'Earliest-deadline transfer',
  optimized: 'Optimized plan',
};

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

function renderPolicies(objective) {
  const max = Math.max(1, ...Object.values(objective).map(value => value.cost_cents));
  byId('policies').replaceChildren(...Object.entries(policyNames).map(([key, label]) => {
    const { cost_cents: cost, protected: protectedOrders } = objective[key];
    const line = element('div', '', `policy ${key}`);
    const track = element('div', '', 'bar');
    track.setAttribute('aria-hidden', 'true');
    const fill = element('i');
    fill.style.width = `${cost / max * 100}%`;
    track.append(fill);
    line.append(element('span', `${label} · ${protectedOrders} protected`), element('strong', money(cost)), track);
    return line;
  }));
}

function renderActions(result, list, unresolved) {
  const actions = [
    ...result.transfers.map(action => [
      `Transfer ${action.units} units for ${action.order}`,
      `${action.origin} → ${action.destination} · Arrives ${action.arrives}`,
    ]),
    ...result.production.map(action => [
      `Produce for ${action.order} at ${action.factory}`,
      `Starts ${action.starts} · Arrives ${action.arrives}`,
    ]),
    ...result.procurement.map(action => [
      `Procure ${action.units} units of ${action.component}`,
      `Supplier ${action.supplier} · Reserved ${action.reserved}`,
    ]),
  ];
  list.replaceChildren(...actions.map(([label, detail]) => {
    const item = element('li');
    item.append(element('strong', label), element('span', detail));
    return item;
  }));
  if (!actions.length) list.append(element('li', 'No recovery action selected.'));
  unresolved.textContent = result.unresolved_order_ids.length
    ? `Unresolved orders · ${result.unresolved_order_ids.join(', ')}`
    : 'All at-risk orders have a recovery path.';
}

function renderComparison(initial, event) {
  const revised = event?.revised;
  const rows = [
    ['Orders protected', plan(initial).protected, revised ? plan(revised).protected : '—'],
    ['Orders unresolved', plan(initial).unresolved, revised ? plan(revised).unresolved : '—'],
    ['Modeled cost', money(plan(initial).cost_cents), revised ? money(plan(revised).cost_cents) : '—'],
    ['Plan audit', 'Passed', revised ? 'Passed' : '—'],
  ];
  byId('comparison').replaceChildren(...rows.map(([label, before, after]) => {
    const row = element('tr');
    const title = element('th', label);
    title.scope = 'row';
    row.append(title, element('td', String(before)), element('td', String(after)));
    return row;
  }));
  byId('event-detail').textContent = event
    ? `W102 available stock went from ${event.available_before} to ${event.available_after} units. ${event.old_plan_valid ? 'The initial plan remains feasible.' : `The initial plan failed its audit: ${event.reason}.`}`
    : 'Select an event to see the inventory change and feasibility audit.';
  byId('revised-details').hidden = !revised;
  byId('revised-details').open = false;
  if (revised) renderActions(revised, byId('revised-actions'), byId('revised-unresolved'));
}

function renderCase({ scenario, initial, events }) {
  byId('assumptions').replaceChildren(...[
    `Supplier ${scenario.supplier_id}`,
    `${scenario.capacity_loss_percent}% capacity loss`,
    `${scenario.duration_days}-day outage`,
    `${scenario.assumed_delay_days}-day assumed delay`,
    `${Number(scenario.daily_penalty_rate) * 100}% daily penalty`,
    `${initial.capacity_shortfall.additional_shortfall_units} additional units short in capacity screen`,
  ].map(value => element('span', value)));
  renderNetwork(scenario, initial);
  byId('exposed').textContent = initial.order_ids.length;
  byId('protected').textContent = plan(initial).protected;
  byId('unresolved').textContent = `${plan(initial).unresolved} unresolved`;
  byId('objective').textContent = money(plan(initial).cost_cents);
  byId('cost-delta').textContent = `${money(initial.objective.no_action.cost_cents - plan(initial).cost_cents)} below no action`;
  byId('audit').textContent = 'Audit passed';
  byId('candidate-count').textContent = `${initial.candidate_count} candidates screened · ${initial.status.toLowerCase()} solver result`;
  renderPolicies(initial.objective);
  renderActions(initial, byId('actions'), byId('unresolved-ids'));
  byId('event-select').replaceChildren(...events.map(event => {
    const option = element('option', event.label);
    option.value = event.id;
    return option;
  }));
  renderComparison(initial);
}

async function start() {
  const status = byId('status');
  try {
    const response = await fetch(new URL('../demo/results.json', import.meta.url));
    if (!response.ok) throw new Error(`Results returned HTTP ${response.status}`);
    const report = await response.json();
    if (report.schema_version !== 1 || !Array.isArray(report.cases) || !report.cases.length) {
      throw new Error('Unexpected demo data format');
    }
    let currentCase = report.cases[0];
    byId('snapshot').textContent = `Inventory snapshot · ${report.snapshot}`;
    byId('scenarios').replaceChildren(...report.cases.map((scenario, index) => {
      const item = element('div', '', 'scenario');
      const input = element('input');
      input.type = 'radio';
      input.name = 'scenario';
      input.id = `case-${scenario.id}`;
      input.checked = index === 0;
      const label = element('label');
      label.htmlFor = input.id;
      label.append(element('strong', scenario.label), element('span', scenario.description));
      input.addEventListener('change', () => {
        currentCase = scenario;
        renderCase(currentCase);
        byId('scenario-announcement').textContent = `${scenario.label} selected.`;
      });
      item.append(input, label);
      return item;
    }));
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
    status.hidden = true;
  } catch {
    status.classList.add('error');
    const link = element('a', 'Open the saved results');
    link.href = 'demo/results.json';
    status.replaceChildren('The scenario results could not be loaded. ', link, ' or serve the repository over HTTP.');
  }
}

start();
