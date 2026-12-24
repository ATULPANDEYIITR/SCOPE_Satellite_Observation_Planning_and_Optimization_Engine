#include "scope/scheduler.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <functional>
#include <limits>
#include <stdexcept>
#include <tuple>
#include <unordered_map>
#include <unordered_set>

namespace scope {
namespace {
struct Candidate { std::size_t request, opportunity, satellite; double score; };
struct Slot { std::size_t request, satellite, opportunity; std::int64_t start, end; double score; };

bool within(double x, double lo, double hi) {
    return std::isfinite(x) && x >= lo && x <= hi;
}
double utility(const ObservationRequest& r, const Opportunity& o) {
    const double score = r.priority * 100.0 + o.quality * 25.0 + o.elevationDeg * 0.2
        - o.cloudCover * 20.0 - o.slewDeg * 0.05;
    return std::round(score * 1000000.0) / 1000000.0;
}
}

ObservationPlanner::ObservationPlanner(PlannerOptions options) : options_(options) {
    if (options_.maxSearchNodes == 0 || options_.maxSearchNodes > 5000000)
        throw std::invalid_argument("maxSearchNodes must be between 1 and 5,000,000");
}

PlanResult ObservationPlanner::plan(std::int64_t horizonStart, std::int64_t horizonEnd,
    const std::vector<Satellite>& satellites, const std::vector<ObservationRequest>& requests) const {
    constexpr std::int64_t limit = 400000000000LL;
    if (horizonStart < -limit || horizonEnd > limit || horizonEnd <= horizonStart)
        throw std::invalid_argument("planning horizon must have a positive supported duration");
    if (satellites.empty()) throw std::invalid_argument("at least one satellite is required");

    std::unordered_map<std::string, std::size_t> satIndex;
    for (std::size_t i = 0; i < satellites.size(); ++i) {
        const auto& s = satellites[i];
        if (s.id.empty() || !satIndex.emplace(s.id, i).second)
            throw std::invalid_argument("satellite identifiers must be non-empty and unique");
        if (!std::isfinite(s.maxSlewDeg) || (s.maxSlewDeg >= 0 && !within(s.maxSlewDeg, 0, 180))
            || s.turnaroundSeconds < 0 || s.turnaroundSeconds > limit
            || s.maxObservationSeconds < 0 || s.maxObservationSeconds > limit
            || !std::isfinite(s.maxEnergyUnits) || s.maxEnergyUnits < -1.0
            || (s.maxEnergyUnits >= 0 && !within(s.maxEnergyUnits, 0.000001, 1000000000.0)))
            throw std::invalid_argument("invalid satellite constraints");
    }

    std::unordered_set<std::string> ids;
    std::vector<std::vector<Candidate>> choices(requests.size());
    for (std::size_t ri = 0; ri < requests.size(); ++ri) {
        const auto& r = requests[ri];
        if (r.id.empty() || r.targetId.empty() || !ids.insert(r.id).second)
            throw std::invalid_argument("request IDs must be unique and IDs cannot be empty");
        if (r.priority < 1 || r.priority > 5 || r.durationSeconds <= 0 || r.durationSeconds > limit
            || r.minRevisitSeconds < 0 || r.minRevisitSeconds > limit
            || !within(r.minElevationDeg, 0, 90) || !within(r.maxCloudCover, 0, 1))
            throw std::invalid_argument("invalid observation request constraints");
        for (std::size_t oi = 0; oi < r.opportunities.size(); ++oi) {
            const auto& o = r.opportunities[oi];
            const auto it = satIndex.find(o.satelliteId);
            if (it == satIndex.end()) throw std::invalid_argument("opportunity references unknown satellite");
            if (o.startSeconds < horizonStart || o.endSeconds > horizonEnd || o.endSeconds <= o.startSeconds
                || !within(o.elevationDeg, 0, 90) || !within(o.cloudCover, 0, 1)
                || !within(o.slewDeg, 0, 180) || !within(o.quality, 0, 1)
                || !within(o.energyUnits, 0, 1000000000.0))
                throw std::invalid_argument("invalid opportunity window or metrics");
            const auto& s = satellites[it->second];
            if (o.endSeconds - o.startSeconds < r.durationSeconds || o.elevationDeg < r.minElevationDeg
                || o.cloudCover > r.maxCloudCover || (s.maxSlewDeg >= 0 && o.slewDeg > s.maxSlewDeg))
                continue;
            choices[ri].push_back({ri, oi, it->second, utility(r, o)});
        }
        std::sort(choices[ri].begin(), choices[ri].end(), [&](const Candidate& a, const Candidate& b) {
            if (a.score != b.score) return a.score > b.score;
            const auto& x = r.opportunities[a.opportunity];
            const auto& y = r.opportunities[b.opportunity];
            if (x.startSeconds != y.startSeconds) return x.startSeconds < y.startSeconds;
            return satellites[a.satellite].id < satellites[b.satellite].id;
        });
    }

    std::vector<std::size_t> order(requests.size());
    for (std::size_t i = 0; i < order.size(); ++i) order[i] = i;
    std::stable_sort(order.begin(), order.end(), [&](std::size_t a, std::size_t b) {
        if (choices[a].size() != choices[b].size()) return choices[a].size() < choices[b].size();
        const double sa = choices[a].empty() ? 0 : choices[a].front().score;
        const double sb = choices[b].empty() ? 0 : choices[b].front().score;
        if (sa != sb) return sa > sb;
        if (requests[a].priority != requests[b].priority) return requests[a].priority > requests[b].priority;
        return requests[a].id < requests[b].id;
    });

    PlanResult result;
    const auto mandatoryCount = static_cast<std::size_t>(std::count_if(
        requests.begin(), requests.end(), [](const ObservationRequest& request) { return request.mandatory; }));
    bool bestValid = mandatoryCount == 0;
    double bestScore = bestValid ? 0.0 : -1.0;
    std::vector<Slot> current, best;
    bool truncated = false;
    auto scheduleKey = [&](const std::vector<Slot>& slots) {
        std::vector<std::tuple<std::int64_t, std::string, std::string>> key;
        key.reserve(slots.size());
        for (const auto& slot : slots)
            key.emplace_back(slot.start, requests[slot.request].id, satellites[slot.satellite].id);
        std::sort(key.begin(), key.end());
        return key;
    };
    auto earliest = [&](const Candidate& c) -> bool {
        const auto& r = requests[c.request];
        const auto& o = r.opportunities[c.opportunity];
        const auto& s = satellites[c.satellite];
        std::int64_t start = o.startSeconds;
        for (std::size_t pass = 0; pass <= current.size() + 1; ++pass) {
            const auto before = start;
            for (const auto& old : current) {
                if (old.satellite != c.satellite) continue;
                if (start < old.end + s.turnaroundSeconds
                    && start + r.durationSeconds + s.turnaroundSeconds > old.start)
                    start = old.end + s.turnaroundSeconds;
            }
            for (const auto& old : current) {
                if (requests[old.request].targetId != r.targetId) continue;
                const auto revisit = std::max(r.minRevisitSeconds, requests[old.request].minRevisitSeconds);
                if (revisit && std::llabs(start - old.start) < revisit)
                    start = old.start + revisit;
            }
            if (start == before) return start <= o.endSeconds - r.durationSeconds;
            if (start > o.endSeconds - r.durationSeconds) return false;
        }
        return false;
    };
    std::function<void(const std::vector<std::size_t>&, double)> visit =
        [&](const std::vector<std::size_t>& pending, double score) {
            if (truncated) return;
            if (result.searchNodes >= options_.maxSearchNodes) { truncated = true; return; }
            ++result.searchNodes;
            const auto selectedMandatory = static_cast<std::size_t>(std::count_if(
                current.begin(), current.end(), [&](const Slot& slot) { return requests[slot.request].mandatory; }));
            if (selectedMandatory == mandatoryCount) {
                if (score > bestScore + 1e-9 || (std::abs(score - bestScore) <= 1e-9
                    && (current.size() > best.size() || (current.size() == best.size()
                        && scheduleKey(current) < scheduleKey(best))))) {
                    bestScore = score;
                    best = current;
                    bestValid = true;
                }
            }
            double bound = score;
            for (auto ri : pending) if (!choices[ri].empty()) bound += choices[ri].front().score;
            if (bound < bestScore - 1e-9) return;
            for (std::size_t p = 0; p < pending.size(); ++p) {
                const auto ri = pending[p];
                std::vector<std::size_t> rest;
                rest.reserve(pending.size() - 1);
                for (std::size_t j = 0; j < pending.size(); ++j) if (j != p) rest.push_back(pending[j]);
                for (const auto& c : choices[ri]) {
                    const auto& s = satellites[c.satellite];
                    const auto count = std::count_if(current.begin(), current.end(),
                        [&](const Slot& x) { return x.satellite == c.satellite; });
                    if (s.maxObservations && static_cast<std::size_t>(count) >= s.maxObservations) continue;
                    std::int64_t usedSeconds = 0;
                    double usedEnergy = 0.0;
                    for (const auto& slot : current) {
                        if (slot.satellite != c.satellite) continue;
                        usedSeconds += requests[slot.request].durationSeconds;
                        usedEnergy += requests[slot.request].opportunities[slot.opportunity].energyUnits;
                    }
                    if (s.maxObservationSeconds > 0 && usedSeconds + requests[ri].durationSeconds > s.maxObservationSeconds) continue;
                    const auto& candidateOpportunity = requests[ri].opportunities[c.opportunity];
                    if (s.maxEnergyUnits >= 0 && usedEnergy + candidateOpportunity.energyUnits > s.maxEnergyUnits + 1e-9) continue;
                    if (!earliest(c)) continue;
                    const auto& o = requests[ri].opportunities[c.opportunity];
                    std::int64_t start = o.startSeconds;
                    for (std::size_t pass = 0; pass <= current.size() + 1; ++pass) {
                        const auto before = start;
                        for (const auto& old : current)
                            if (old.satellite == c.satellite && start < old.end + s.turnaroundSeconds
                                && start + requests[ri].durationSeconds + s.turnaroundSeconds > old.start)
                                start = old.end + s.turnaroundSeconds;
                        for (const auto& old : current)
                            if (requests[old.request].targetId == requests[ri].targetId) {
                                const auto gap = std::max(requests[ri].minRevisitSeconds,
                                                          requests[old.request].minRevisitSeconds);
                                if (gap && std::llabs(start - old.start) < gap) start = old.start + gap;
                            }
                        if (start == before) break;
                    }
                    const auto end = start + requests[ri].durationSeconds;
                    if (end > o.endSeconds) continue;
                    current.push_back({ri, c.satellite, c.opportunity, start, end, c.score});
                    visit(rest, score + c.score);
                    current.pop_back();
                    if (truncated) return;
                }
            }
        };
    visit(order, 0.0);
    result.objectiveScore = std::max(0.0, bestScore);
    result.optimalityProven = !truncated;
    result.mandatorySatisfied = bestValid;
    std::sort(best.begin(), best.end(), [&](const Slot& a, const Slot& b) {
        if (a.start != b.start) return a.start < b.start;
        if (satellites[a.satellite].id != satellites[b.satellite].id)
            return satellites[a.satellite].id < satellites[b.satellite].id;
        return requests[a.request].id < requests[b.request].id;
    });
    std::unordered_set<std::size_t> selected;
    for (const auto& x : best) {
        selected.insert(x.request);
        const auto& chosenOpportunity = requests[x.request].opportunities[x.opportunity];
        result.schedule.push_back({requests[x.request].id, requests[x.request].targetId,
            satellites[x.satellite].id, x.start, x.end, x.score,
            chosenOpportunity.energyUnits, requests[x.request].mandatory});
    }
    for (std::size_t i = 0; i < requests.size(); ++i)
        if (!selected.count(i)) result.unplannedRequestIds.push_back(requests[i].id);
    std::sort(result.unplannedRequestIds.begin(), result.unplannedRequestIds.end());
    return result;
}
} // namespace scope
