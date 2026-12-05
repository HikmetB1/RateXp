import React from "react";
import { Link } from "react-router-dom";
import { AppHeader } from "@dynatrace/strato-components/layouts";
import Colors from "@dynatrace/strato-design-tokens/colors";
import { docsUrl } from "../dashboard/docsUrl";

export const Header = () => {
  return (
    <AppHeader>
      <AppHeader.Navigation>
        <AppHeader.Logo as={Link} to="/" appName="RateXp" />
        {/* A link, so the docs open in a new tab, as the RateXp app's Docs button does.
            The outline is the yellow of Strato's filled warning button. */}
        <AppHeader.NavigationItem
          href={docsUrl}
          target="_blank"
          rel="noopener noreferrer"
          title="Read the RateXp docs"
          style={{ border: `2px solid ${Colors.Background.Field.Warning.Accent}` }}
        >
          Docs
        </AppHeader.NavigationItem>
      </AppHeader.Navigation>
    </AppHeader>
  );
};
