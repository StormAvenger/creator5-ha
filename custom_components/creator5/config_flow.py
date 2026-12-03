"""Local credentials are stored by Home Assistant in its config entry."""

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import ALERT_KINDS, CONF_CHECK_CODE, CONF_MODEL, CONF_SERIAL, DOMAIN
from .creator5py import AuthenticationError, Creator5Client, PrinterError
from .creator5py.client import private_address
from .creator5py.discovery import discover_identity
from .delivery import OFF, available_targets
from .settings import CONTROL_GROUPS, stored_options, validated_options

PRODUCT_MODELS = {40: "Creator 5", 41: "Creator 5 Pro"}


class Creator5ConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Creator5OptionsFlow()

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            data = {**entry.data, CONF_CHECK_CODE: user_input[CONF_CHECK_CODE].strip()}
            try:
                await Creator5Client(
                    async_get_clientsession(self.hass),
                    data[CONF_HOST],
                    data[CONF_SERIAL],
                    data[CONF_CHECK_CODE],
                ).get_status()
            except AuthenticationError:
                errors["base"] = "invalid_auth"
            except PrinterError:
                errors["base"] = "cannot_connect"
            except ValueError:
                errors["base"] = "invalid_config"
            else:
                return self.async_update_reload_and_abort(entry, data_updates=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CHECK_CODE): selector.TextSelector(
                        selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                    ),
                }
            ),
        )

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            check_code = user_input[CONF_CHECK_CODE].strip()
            try:
                private_address(host)
                if not check_code:
                    raise ValueError("Empty LAN code")
            except ValueError:
                errors["base"] = "invalid_config"
            else:
                try:
                    # One directed identity request; never scan or broadcast.
                    identity = await discover_identity(host)
                except PrinterError:
                    errors["base"] = "discovery_failed"
                else:
                    expected_model = PRODUCT_MODELS.get(identity.product_id)
                    if expected_model is None:
                        errors["base"] = "unsupported_model"
                    else:
                        await self.async_set_unique_id(identity.serial)
                        # The serial was just read from this address, so a DHCP
                        # move is safe to record; the LAN code is left to reauth.
                        self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                        data = {
                            CONF_HOST: host,
                            CONF_SERIAL: identity.serial,
                            CONF_CHECK_CODE: check_code,
                        }
                        errors, model = await self._verify(data, expected_model)
                        if not errors:
                            return self.async_create_entry(
                                title=model, data={**data, CONF_MODEL: model}
                            )
        return self.async_show_form(
            step_id="user",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): str,
                    vol.Required(CONF_CHECK_CODE): selector.TextSelector(
                        selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                    ),
                }
            ),
        )

    async def _verify(self, data, expected_model):
        """One authenticated status read; return form errors and the verified model."""
        try:
            status = await Creator5Client(
                async_get_clientsession(self.hass),
                data[CONF_HOST],
                data[CONF_SERIAL],
                data[CONF_CHECK_CODE],
            ).get_status()
        except AuthenticationError:
            return {"base": "invalid_auth"}, None
        except PrinterError:
            return {"base": "cannot_connect"}, None
        except ValueError:
            return {"base": "invalid_config"}, None
        if status.model != expected_model:
            return {"base": "model_mismatch"}, None
        return {}, status.model

    async def async_step_reconfigure(self, user_input=None):
        """Change the address or LAN code of the same physical printer."""
        entry = self._get_reconfigure_entry()
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            check_code = user_input[CONF_CHECK_CODE].strip()
            try:
                private_address(host)
                if not check_code:
                    raise ValueError("Empty LAN code")
            except ValueError:
                errors["base"] = "invalid_config"
            else:
                try:
                    identity = await discover_identity(host)
                except PrinterError:
                    errors["base"] = "discovery_failed"
                else:
                    expected_model = PRODUCT_MODELS.get(identity.product_id)
                    if expected_model is None:
                        errors["base"] = "unsupported_model"
                    else:
                        await self.async_set_unique_id(identity.serial)
                        # Never repoint an entry (and its history) at another printer.
                        self._abort_if_unique_id_mismatch(reason="wrong_printer")
                        data = {
                            **entry.data,
                            CONF_HOST: host,
                            CONF_CHECK_CODE: check_code,
                        }
                        errors, model = await self._verify(data, expected_model)
                        if not errors:
                            return self.async_update_reload_and_abort(
                                entry, data_updates={**data, CONF_MODEL: model}
                            )
        return self.async_show_form(
            step_id="reconfigure",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str,
                    vol.Required(CONF_CHECK_CODE): selector.TextSelector(
                        selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                    ),
                }
            ),
        )


def _number(low, high):
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=low, max=high, step=1, mode=selector.NumberSelectorMode.BOX
        )
    )


def _flatten(user_input):
    """Sections submit nested dictionaries; options are stored flat."""
    flat = {}
    for key, value in user_input.items():
        if isinstance(value, dict):
            flat.update(value)
        else:
            flat[key] = value
    return flat


class Creator5OptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                options = validated_options(_flatten(user_input), self.config_entry.data[CONF_HOST])
            except ValueError:
                errors["base"] = "invalid_options"
            else:
                return self.async_create_entry(title="", data=options)
        current = stored_options(self.config_entry.options, self.config_entry.data[CONF_HOST])

        def field(key, value_type=bool, optional=False):
            marker = vol.Optional if optional else vol.Required
            return marker(key, default=current[key]), value_type

        targets = {OFF: "Off (no notifications)", **available_targets(self.hass)}
        if current["notify_target"] not in targets:
            # E.g. a phone removed from Home Assistant: keep it visible, not silently changed.
            targets[current["notify_target"]] = f"{current['notify_target']} (not available)"
        sections = {
            "notifications": (
                False,
                [
                    field(
                        "notify_target",
                        selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=[{"value": k, "label": v} for k, v in targets.items()]
                            )
                        ),
                    ),
                    field(
                        "notify_kinds",
                        selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=[{"value": k, "label": v} for k, v in ALERT_KINDS.items()],
                                multiple=True,
                                mode=selector.SelectSelectorMode.LIST,
                            )
                        ),
                    ),
                    field("alert_snapshots"),
                    field("snapshot_light_seconds", _number(0, 30)),
                    field("bed_cooled_c", _number(20, 70)),
                    field("pause_alert_minutes", _number(1, 120)),
                    field("offline_alert_minutes", _number(1, 30)),
                ],
            ),
            "auto_clear": (
                False,
                [
                    field("auto_dismiss_completion"),
                    field("auto_dismiss_minutes", _number(1, 240)),
                ],
            ),
            "monitoring": (
                True,
                [
                    field("poll_seconds", _number(5, 300)),
                    field("camera_enabled"),
                    field("camera_stream_url", str, optional=True),
                    field("show_setup_sidebar"),
                ],
            ),
            "controls": (
                True,
                [field("file_controls")] + [field(group) for group in CONTROL_GROUPS],
            ),
            "maintenance": (
                True,
                [
                    field("bed_cleaning_hours", _number(0, 10000)),
                    field("rail_lubrication_hours", _number(0, 10000)),
                    field("nozzle_inspection_hours", _number(0, 10000)),
                ],
            ),
        }
        slot_selector = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[{"value": "0", "label": "Unassigned"}]
                + [{"value": str(slot), "label": f"Slot {slot}"} for slot in range(1, 5)]
            )
        )
        tools = []
        for tool in range(1, 5):
            tools.append(
                (
                    vol.Required(f"tool_{tool}_slot", default=str(current[f"tool_{tool}_slot"])),
                    slot_selector,
                )
            )
            tools.append(field(f"tool_{tool}_note", str, optional=True))
        sections["tools"] = (True, tools)
        schema = {
            vol.Required(name): section(vol.Schema(dict(fields)), {"collapsed": collapsed})
            for name, (collapsed, fields) in sections.items()
        }
        path = self.hass.data.get(DOMAIN, {}).get("setup_panel_path", "creator5-setup")
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(schema),
            errors=errors,
            description_placeholders={"setup_url": f"/{path}"},
        )
