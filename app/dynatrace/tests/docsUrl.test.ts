import { describe, expect, it, vi } from "vitest";
import { docsUrl } from "../ui/app/dashboard/docsUrl";

describe("docsUrl", () => {
  it("opens the prod docs in an app whose id does not end in .dev", () => {
    expect(docsUrl).toBe("https://ratexp-core.azurewebsites.net/guide/");
  });

  it("opens the dev docs in the dev copy, whose app id ends in .dev", async () => {
    vi.resetModules();
    vi.doMock("@dynatrace-sdk/app-environment", () => ({ getAppId: () => "my.ratexp.dev" }));
    const devCopy = await import("../ui/app/dashboard/docsUrl");
    vi.doUnmock("@dynatrace-sdk/app-environment");
    expect(devCopy.docsUrl).toBe("https://ratexp-dev-core.azurewebsites.net/guide/");
  });
});
