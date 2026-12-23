# GitHub App

The factory works on issues as a GitHub App, not as a person. The App of the first version is reused, so there is nothing to do when `ai-factory` was set up on this Mac.

For a new App:

1. Open [New GitHub App](https://github.com/settings/apps/new). Turn the webhook off. Give it these repository permissions: **Contents**, **Issues** and **Pull requests**, each read and write.
2. Install it on `ai-factory-websites` only. The number at the end of the page address is the installation id.
3. Create a private key, put it in the Keychain and delete the file:

   ```bash
   security add-generic-password -U -a "$USER" -s ai-factory-github-app-pem -w "$(base64 < key.pem | tr -d '\n')"
   rm key.pem
   ```

4. Write the two ids, which are not secret, to `~/.config/ai-factory/env`:

   ```bash
   export GITHUB_APP_ID="<app id>"
   export GITHUB_INSTALLATION_ID="<installation id>"
   ```

5. Run `task apply`. It installs the factory in the cluster.

`task apply` reads the key from the Keychain and writes it to the Kubernetes Secret `factory-github-app`, never to the Terraform state. The browser checks, which the factory starts, do not get it.

After replacing the key, increment `secret_version` in `infra/terraform/modules/factory/variables.tf` and run `task apply`.
