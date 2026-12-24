const composeMixins = (Base, ...mixins) => mixins.reduce((acc, m) => m(acc), Base);

import { setEvHeroCardRef } from "./constants.js";
import { CardCoreMixin } from "./card/core.js";
import { CardConfigMixin } from "./card/config.js";
import { DataApiMixin } from "./data/api.js";
import { LocaleUnitsMixin } from "./card/locale_units.js";
import { RoadStatsMixin } from "./data/road_stats.js";
import { AbosMixin } from "./data/abos.js";
import { TagsMixin } from "./data/tags.js";
import { MetaMixin } from "./data/meta.js";
import { NormalizeMixin } from "./data/normalize.js";
import { HistoryExtractMixin } from "./data/history_extract.js";
import { HistoryTripsMixin } from "./data/history_trips.js";
import { DataStatsMixin } from "./data/stats.js";
import { RouteMapMixin } from "./charts/route_map.js";
import { SvgChartsMixin } from "./charts/svg_charts.js";
import { ChargeCurvesMixin } from "./charts/charge_curves.js";
import { LiveChargeChartsMixin } from "./charts/live_charge.js";
import { CardActionsMixin } from "./card/actions.js";
import { RangeMapSheetMixin } from "./sheets/range_map.js";
import { BatterySheetMixin } from "./sheets/battery.js";
import { InsightsSheetMixin } from "./sheets/insights.js";
import { ChargePlannerSheetMixin } from "./sheets/charge_planner.js";
import { ChargeHistorySheetMixin } from "./sheets/charge_history.js";
import { TripScoreSheetMixin } from "./sheets/trip_score.js";
import { StatsEfficiencyMixin } from "./sheets/stats_efficiency.js";
import { TripDetailSheetMixin } from "./sheets/trip_detail.js";
import { TripListSheetMixin } from "./sheets/trip_list.js";
import { StatsRenderMixin } from "./sheets/stats_render.js";
import { HeroComponentMixin } from "./components/hero.js";
import { VehicleStatusMixin } from "./components/vehicle_status.js";
import { CommunityShareMixin } from "./sheets/community_share.js";
import { CommunityFriendsMixin } from "./sheets/community_friends.js";
import { ClimateControlsMixin } from "./sheets/climate_controls.js";
import { SettingsSheetMixin } from "./sheets/settings_sheet.js";
import { WrappedShareMixin } from "./sheets/wrapped_share.js";
import { WrappedSheetMixin } from "./sheets/wrapped.js";
import { WhatsNewMixin } from "./sheets/whats_new.js";
import { DomStyles1Mixin } from "./templates/styles_1.js";
import { DomStyles2Mixin } from "./templates/styles_2.js";
import { DomStyles3Mixin } from "./templates/styles_3.js";
import { DomStyles4Mixin } from "./templates/styles_4.js";
import { DomStyles5Mixin } from "./templates/styles_5.js";
import { DomHtml1Mixin } from "./templates/html_1.js";
import { DomHtml2Mixin } from "./templates/html_2.js";
import { DomHtml3Mixin } from "./templates/html_3.js";
import { DomHtml4Mixin } from "./templates/html_4.js";
import { DomHtml5Mixin } from "./templates/html_5.js";
import { DomEventsHelpersMixin } from "./bindings/events_helpers.js";
import { DomEvents1Mixin } from "./bindings/events_1.js";
import { DomEvents2Mixin } from "./bindings/events_2.js";
import { DomEvents3Mixin } from "./bindings/events_3.js";
import { BuildDomMixin } from "./templates/build_dom.js";
import { ThemeApplyMixin } from "./themes/apply.js";
import { installGlobalThemeRegistry } from "./themes/registry.js";
import { EditorCoreMixin } from "./editor/editor_core.js";
import { EditorRenderMixin } from "./editor/editor_render.js";
import { EditorThemesMixin } from "./editor/editor_themes.js";

installGlobalThemeRegistry();

class EvHeroCard extends composeMixins(
  HTMLElement,
  CardCoreMixin,
  CardConfigMixin,
  DataApiMixin,
  LocaleUnitsMixin,
  RoadStatsMixin,
  AbosMixin,
  TagsMixin,
  MetaMixin,
  NormalizeMixin,
  HistoryExtractMixin,
  HistoryTripsMixin,
  DataStatsMixin,
  RouteMapMixin,
  SvgChartsMixin,
  ChargeCurvesMixin,
  LiveChargeChartsMixin,
  CardActionsMixin,
  RangeMapSheetMixin,
  BatterySheetMixin,
  InsightsSheetMixin,
  ChargePlannerSheetMixin,
  ChargeHistorySheetMixin,
  TripScoreSheetMixin,
  StatsEfficiencyMixin,
  TripDetailSheetMixin,
  TripListSheetMixin,
  StatsRenderMixin,
  HeroComponentMixin,
  VehicleStatusMixin,
  ClimateControlsMixin,
  SettingsSheetMixin,
  WrappedShareMixin,
  WrappedSheetMixin,
  WhatsNewMixin,
  CommunityShareMixin,
  CommunityFriendsMixin,
  DomStyles1Mixin,
  DomStyles2Mixin,
  DomStyles3Mixin,
  DomStyles4Mixin,
  DomStyles5Mixin,
  DomHtml1Mixin,
  DomHtml2Mixin,
  DomHtml3Mixin,
  DomHtml4Mixin,
  DomHtml5Mixin,
  DomEventsHelpersMixin,
  DomEvents1Mixin,
  DomEvents2Mixin,
  DomEvents3Mixin,
  BuildDomMixin,
  ThemeApplyMixin
) {}
setEvHeroCardRef(EvHeroCard);

class EvHeroCardEditor extends composeMixins(
  HTMLElement,
  EditorCoreMixin,
  EditorRenderMixin,
  EditorThemesMixin
) {}

if (!customElements.get("ev-hero-card-editor")) {
  customElements.define("ev-hero-card-editor", EvHeroCardEditor);
}

if (!customElements.get("ev-hero-card")) {
  customElements.define("ev-hero-card", EvHeroCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "ev-hero-card")) {
  window.customCards.push({
    type: "ev-hero-card",
    name: "EV Hero Card",
    description: "Multilingual, unit-aware Bento EV Cockpit with charging curves, trip log, route maps, climate & cost tracking.",
    preview: true,
  });
}
