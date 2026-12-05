// The docs site that the header's Docs button opens: the one that the core of this copy's
// environment serves at /guide/ (docs-server/mkdocs.yml). infra/main.tf names prod's core
// ratexp-core and dev's core ratexp-dev-core.
import { environment } from "./loadDashboard";

const CORE_NAME = environment === "dev" ? "ratexp-dev-core" : "ratexp-core";

export const docsUrl = `https://${CORE_NAME}.azurewebsites.net/guide/`;
