# Robust Light

Robust Light is a Home Assistant custom integration that provides a hardened proxy light helper. It wraps unreliable lights (such as problematic Zigbee bulbs or LED controllers) and ensures their state matches the commanded state.

## Features
- **Command Chunking**: Separates color and brightness adjustments instead of sending a single composite payload, avoiding confusing some poorly implemented firmwares.
- **In-Flight Fade Tracking**: Periodically monitors the state during long fades to ensure the device doesn't stop responding mid-transition.
- **Exponential Backoff Retries**: Applies exponential backoff rolloff to resend failed instructions if the light does not report the expected state.
- **Clean Entity Hiding**: Automatically hides the original underlying light entity in the UI entity registry so you only interact with the robust version.

## Installation

### HACS
1. Open HACS in Home Assistant.
2. Go to "Integrations".
3. Click the three dots in the top right corner and select "Custom repositories".
4. Add the URL to this repository (`https://github.com/MarkGodwin/hacs_robust_light`) and select "Integration" as the category.
5. Click "Add".
6. Install the "Robust Light" repository.
7. Restart Home Assistant.

### Manual Setup
1. Copy the `custom_components/robust_light` directory into your Home Assistant `custom_components` directory.
2. Restart Home Assistant.

## Setup via UI
1. Go to **Settings -> Devices & Services** in Home Assistant.
2. Click **Add Integration** in the bottom right corner.
3. Search for **Robust Light**.
4. Select the target light you want to wrap.
5. (Optional) Provide a name, or it will default to the target light's name + " Robust".
6. Configure the options such as delays, chunking, and retry limits via the Integration Options page.
