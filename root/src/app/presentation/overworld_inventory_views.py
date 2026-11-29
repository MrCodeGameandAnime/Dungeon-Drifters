"""Renderer-neutral inventoryview view projections."""

from app.content.hub_economy import get_supply_item
from app.game.party_state import DungeonPhase
from app.items.weapon import Weapon
from app.player.run_items import owned_run_item_definitions
from app.presentation.overworld_models import OverworldItemView, SupplyHealingTargetView
from app.presentation.overworld_view_support import _shared_item_display_name


class InventoryViewBuilder:
    def _inventory_items(self, game_state):
        player = game_state.player_state
        party = game_state.party_state
        items = []
        for index, item in enumerate(player.inventory.items, start=1):
            if isinstance(item, Weapon):
                items.append(
                    OverworldItemView(
                        selection_key=f"owned-item-{index}",
                        display_name=item.name,
                        quantity=1,
                        description=item.description,
                        location_label="Personal",
                    )
                )
        for definition in owned_run_item_definitions(player.character_run_state):
            items.append(
                OverworldItemView(
                    selection_key=f"run-item:{definition.item_id.value}",
                    display_name=definition.display_name,
                    quantity=player.character_run_state.item_quantity(
                        definition.item_id
                    ),
                    description=definition.description,
                    location_label="Personal",
                )
            )
        shared_items = game_state.party_state.shared_items
        for item_id, quantity in sorted(
            shared_items.items(),
            key=lambda item: _shared_item_display_name(item[0]),
        ):
            items.append(
                OverworldItemView(
                    selection_key=f"shared-item:{item_id}",
                    display_name=_shared_item_display_name(item_id),
                    quantity=quantity,
                    description="Shared crafting material or weapon component.",
                    location_label="Hub Storage",
                )
            )
        for item_id, quantity in sorted(
            party.carried_items.items(),
            key=lambda item: _shared_item_display_name(item[0]),
        ):
            spec = get_supply_item(item_id)
            items.append(
                OverworldItemView(
                    selection_key=f"carried-item:{item_id}",
                    display_name=(
                        spec.display_name
                        if spec is not None
                        else _shared_item_display_name(item_id)
                    ),
                    quantity=quantity,
                    description=(spec.description if spec is not None else "Carried supply."),
                    overworld_use_enabled=(
                        item_id in {"healing_potion", "mana_potion"}
                        and party.phase
                        in {
                            DungeonPhase.HUB,
                            DungeonPhase.PARTY_READY,
                            DungeonPhase.OUTING,
                        }
                        and bool(
                            self._healing_targets(
                                game_state,
                                item_id,
                            )
                        )
                    ),
                    location_label="Carried Pack",
                )
            )
        return tuple(items)

    @staticmethod
    def _healing_targets(game_state, item_id="healing_potion"):
        party = game_state.party_state
        if party.phase not in {
            DungeonPhase.HUB,
            DungeonPhase.PARTY_READY,
            DungeonPhase.OUTING,
        }:
            return ()
        if item_id not in {"healing_potion", "mana_potion"}:
            return ()
        targets = []
        for member in game_state.active_party_members:
            if not member.health.is_alive():
                continue
            if item_id == "healing_potion":
                eligible = member.health.current < member.health.maximum
            else:
                eligible = (
                    member.mana_resource.current
                    < member.mana_resource.maximum
                )
            if eligible:
                targets.append(
                    SupplyHealingTargetView(
                        drifter_id=member.character.profile.drifter_id,
                        display_name=member.character.full_display_name,
                        hp_current=member.health.current,
                        hp_maximum=member.health.maximum,
                        mana_current=member.mana_resource.current,
                        mana_maximum=member.mana_resource.maximum,
                    )
                )
        return tuple(targets)
