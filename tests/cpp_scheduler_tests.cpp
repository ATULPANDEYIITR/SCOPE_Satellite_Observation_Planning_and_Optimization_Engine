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

    bool rejected = false;
    try { (void)scope::ObservationPlanner().plan(10, 10, satellites, requests); }
    catch (const std::invalid_argument&) { rejected = true; }
    require(rejected, "invalid horizon must be rejected");

    const auto bounded = scope::ObservationPlanner({1}).plan(0, 600, satellites, requests);
    require(!bounded.optimalityProven && bounded.searchNodes == 1,
            "node limit must return a non-optimality-proven result");

    const auto empty = scope::ObservationPlanner().plan(0, 100, satellites, {});
    require(empty.schedule.empty() && empty.optimalityProven, "empty mission should be optimal");
    return 0;
}
