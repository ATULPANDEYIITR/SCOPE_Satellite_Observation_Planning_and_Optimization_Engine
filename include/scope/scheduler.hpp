#pragma once

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace scope {

struct Satellite {
    std::string id;
    double maxSlewDeg = -1.0; // Negative means unrestricted.
    std::int64_t turnaroundSeconds = 0;
    std::size_t maxObservations = 0; // Zero means unrestricted.
};

struct Opportunity {
    std::string satelliteId;
    std::int64_t startSeconds = 0;
    std::int64_t endSeconds = 0;
    double elevationDeg = 0.0;
    double cloudCover = 0.0;
    double slewDeg = 0.0;
    double quality = 1.0;
};

struct ObservationRequest {
    std::string id;
    std::string targetId;
    int priority = 1;
    std::int64_t durationSeconds = 1;
    double minElevationDeg = 0.0;
    double maxCloudCover = 1.0;
    std::int64_t minRevisitSeconds = 0;
    std::vector<Opportunity> opportunities;
};

struct ScheduledObservation {
    std::string requestId;
    std::string targetId;
    std::string satelliteId;
    std::int64_t startSeconds = 0;
    std::int64_t endSeconds = 0;
    double utilityScore = 0.0;
};

struct PlannerOptions {
    std::size_t maxSearchNodes = 100000;
};

struct PlanResult {
    std::vector<ScheduledObservation> schedule;
    std::vector<std::string> unplannedRequestIds;
    double objectiveScore = 0.0;
    std::size_t searchNodes = 0;
    bool optimilityProven = true;
};

class ObservationPlanner {
public:
    explicit ObservationPlanner(PlannerOptions options = {});

    PlanResult plan(
        std::int64_t horizonStartSeconds,
        std::int64_t horizonEndSeconds,
        const std::vector<Satellite>& satellites,
        const std::vector<ObservationRequest>& requests) const;

private:
    PlannerOptions options_;
};

} // namespace scope
