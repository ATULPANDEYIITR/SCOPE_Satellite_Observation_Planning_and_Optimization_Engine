#include "scope/scheduler.hpp"

#include <stdexcept>
#include <vector>

namespace {
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
}

int main() {
    const std::vector<scope::Satellite> satellites = {
        {"SAT-A", 30.0, 10, 1}, {"SAT-B", -1.0, 0, 0}
    };
    const std::vector<scope::ObservationRequest> requests = {
        {"LOW", "TARGET-1", 1, 100, 10.0, 0.5, 0,
         {{"SAT-A", 0, 180, 60.0, 0.1, 5.0, 0.9}}},
        {"HIGH", "TARGET-2", 5, 100, 10.0, 0.5, 0,
         {{"SAT-A", 0, 180, 60.0, 0.1, 5.0, 0.9}}},
        {"OTHER", "TARGET-3", 2, 100, 10.0, 0.5, 0,
         {{"SAT-B", 0, 180, 55.0, 0.1, 5.0, 0.8}}}
    };
    const auto result = scope::ObservationPlanner().plan(0, 600, satellites, requests);
    require(result.optimalityProven, "expected optimal result");
    require(result.schedule.size() == 2, "expected two scheduled observations");
    require(result.unplannedRequestIds.size() == 1 && result.unplannedRequestIds[0] == "LOW",
            "expected lower-value conflicting request to remain unplanned");

    const std::vector<scope::Satellite> single = {{"SAT-X", -1.0, 0, 0}};
    const std::vector<scope::ObservationRequest> reorder = {
        {"FLEX", "TARGET-F", 5, 60, 0.0, 1.0, 0,
         {{"SAT-X", 0, 120, 60.0, 0.0, 0.0, 1.0}}},
        {"NARROW", "TARGET-N", 4, 60, 0.0, 1.0, 0,
         {{"SAT-X", 0, 60, 60.0, 0.0, 0.0, 1.0}}}
    };
    const auto reordered = scope::ObservationPlanner().plan(0, 200, single, reorder);
    require(reordered.schedule.size() == 2, "narrow-window request should be schedulable");
    require(reordered.schedule[0].requestId == "NARROW", "narrow window should be scheduled first");

    const std::vector<scope::Satellite> budgetSatellite = {
        {"SAT-BUDGET", -1.0, 0, 0, 100, 1.5}
    };
    const std::vector<scope::ObservationRequest> budgetRequests = {
        {"BUDGET-A", "A", 5, 60, 0.0, 1.0, 0,
         {{"SAT-BUDGET", 0, 600, 60.0, 0.0, 0.0, 1.0, 0.75}}},
        {"BUDGET-B", "B", 4, 60, 0.0, 1.0, 0,
         {{"SAT-BUDGET", 600, 1200, 60.0, 0.0, 0.0, 1.0, 0.75}}}
    };
    const auto budgeted = scope::ObservationPlanner().plan(0, 1800, budgetSatellite, budgetRequests);
    require(budgeted.schedule.size() == 1, "cumulative observation-time budget must be enforced");
    require(budgeted.schedule[0].energyUnits == 0.75, "scheduled energy cost must be preserved");

    const std::vector<scope::Satellite> energySatellite = {
        {"SAT-ENERGY", -1.0, 0, 0, 0, 1.0}
    };
    auto energyRequests = budgetRequests;
    for (auto& request : energyRequests) request.opportunities[0].satelliteId = "SAT-ENERGY";
    const auto energyLimited = scope::ObservationPlanner().plan(0, 1800, energySatellite, energyRequests);
    require(energyLimited.schedule.size() == 1, "cumulative energy budget must be enforced independently");

    auto requiredA = budgetRequests[0];
    auto requiredB = budgetRequests[1];
    requiredA.mandatory = true;
    requiredB.mandatory = true;
    const auto infeasible = scope::ObservationPlanner().plan(
        0, 1800, budgetSatellite, {requiredA, requiredB});
    require(!infeasible.mandatorySatisfied, "infeasible mandatory requests must be reported");
    require(infeasible.optimalityProven && infeasible.schedule.empty(),
            "infeasibility must be proven, not reported as a partial successful plan");

    bool rejected = false;
    try { (void)scope::ObservationPlanner().plan(10, 10, satellites, requests); }
    catch (const std::invalid_argument&) { rejected = true; }
    require(rejected, "invalid horizon must be rejected");

    const auto bounded = scope::ObservationPlanner({1}).plan(0, 600, satellites, requests);
    require(!bounded.optimalityProven && bounded.searchNodes == 1,
            "node limit must return a non-optimality-proven result");

    const auto empty = scope::ObservationPlanner().plan(0, 100, satellites, {});
    require(empty.schedule.empty() && empty.optimalityProven && empty.mandatorySatisfied,
            "empty mission should be optimal and satisfy mandatory constraints");
    return 0;
}
