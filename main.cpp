#include "scope/scheduler.hpp"

#include <iostream>
#include <string>
#include <vector>

namespace {

int runDemo() {
    const std::vector<scope::Satellite> satellites = {
        {"SCOPE-LEO-01", 35.0, 45, 3},
        {"SCOPE-LEO-02", 45.0, 30, 3},
    };
    const std::vector<scope::ObservationRequest> requests = {
        {"REQ-001", "TARGET-DELTA", 5, 180, 20.0, 0.4, 0,
         {{"SCOPE-LEO-01", 1200, 1920, 62.0, 0.1, 8.0, 0.96}}},
        {"REQ-002", "TARGET-ECHO", 4, 240, 15.0, 0.6, 0,
         {{"SCOPE-LEO-01", 1320, 2400, 54.0, 0.25, 12.0, 0.91},
          {"SCOPE-LEO-02", 2700, 3900, 58.0, 0.15, 9.0, 0.93}}},
        {"REQ-003", "TARGET-FOXTROT", 3, 300, 25.0, 0.3, 0,
         {{"SCOPE-LEO-01", 1440, 3300, 70.0, 0.1, 15.0, 0.98}}},
    };
    const auto result = scope::ObservationPlanner().plan(0, 21600, satellites, requests);
    std::cout << "SCOPE C++17 scheduler demo\n"
              << "Scheduled " << result.schedule.size() << " of " << requests.size()
              << " requests; objective=" << result.objectiveScore
              << "; optimality=" << (result.optimalityProven ? "proven" : "not proven") << "\n\n";
    std::cout << "START(s)  END(s)    SATELLITE      REQUEST       TARGET\n";
    for (const auto& item : result.schedule) {
        std::cout << item.startSeconds << "       " << item.endSeconds << "      "
                  << item.satelliteId << "  " << item.requestId << "  " << item.targetId << '\n';
    }
    return 0;
}

} // namespace

int main(int argc, char* argv[]) {
    if (argc > 2) {
        std::cerr << "Usage: scope-demo [--help|--version|--demo]\n";
        return 2;
    }
    const std::string command = argc == 2 ? argv[1] : "--demo";
    if (command == "--help" || command == "-h") {
        std::cout << "SCOPE native scheduling demo\n"
                  << "Usage: scope-demo [--help|--version|--demo]\n"
                  << "The full JSON mission workflow is available through: python -m scope_engine plan FILE\n";
        return 0;
    }
    if (command == "--version") {
        std::cout << "SCOPE native scheduler 1.1.0\n";
        return 0;
    }
    if (command == "--demo") return runDemo();
    std::cerr << "Unknown option: " << command << '\n';
    return 2;
}
