# docs: guides to use, set up and deploy RateXp

These guides explain how to use RateXp, and how to run your own copy of RateXp. Each guide
covers a topic that applies to more than one component of RateXp (core, the RateXp app, the
RateXp Dynatrace app, the seeder and the docs site):

- **[Human evals](./human-evals.md):** The evals that RateXp asks, and how to add your own
  eval.
- **[SDK](./sdk.md):** How your own agent asks for a rating in the place where the run
  happened, with the RateXp SDK for Python or TypeScript.
- **[Read the feedback](./read-the-feedback.md):** Where to view the human evals, and how to
  filter, query and download the human evals.
- **[Config and env](./config-and-env.md):** Where each component keeps its settings and its
  secrets.
- **[Custom deploy](./custom-deploy.md):** How to run your own copy of RateXp.

For why RateXp is built the way it is, see the decision records, for example
[ADR 0001](./adr/0001-one-panel-list-for-every-dashboard.md).

To run, configure, test or deploy one component, see [core](../core/README.md),
[app/ratexp](../app/ratexp/README.md), [app/dynatrace](../app/dynatrace/README.md) or
[seeder](../seeder/README.md).