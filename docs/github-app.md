# GitHub App

`task run` works on issues as a GitHub App, not as a person. The App of the first version is reused, so there is nothing to do when `ai-factory` was set up on this Mac.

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

The key is read from the Keychain when `task run` starts and stays in the memory of that process. Processes it starts, such as the browser checks, do not get it.
