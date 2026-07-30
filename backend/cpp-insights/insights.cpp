// insights.cpp — combined C++ insights module for the Personal Finance
// Dashboard. Contains all three detection algorithms (anomaly detection,
// subscription price-creep, category trend detection), each individually
// callable, plus a single analyze() entry point that runs all three and
// merges their results into one combined payload — this is the function
// the Insights Lambda will actually call once this is packaged as a
// Lambda Layer.

#include <pybind11/pybind11.h>
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <map>
#include <string>
#include <vector>
#include "transaction.hpp"

using json = nlohmann::json;
using std::map;
using std::vector;
using std::string;
using std::sort;
using std::abs;

// ============================================================================
// Anomaly detection (median + MAD outlier flagging)
// ============================================================================

namespace {

struct CategoryStats {
    double median = 0.0;
    double mad = 0.0;  // median absolute deviation
};

map<string, CategoryStats> compute_category_stats(const vector<Transaction>& transactions) {
    map<string, CategoryStats> stats;
    map<string, vector<double>> storage;

    for (const Transaction& transaction : transactions) {
        storage[transaction.category].push_back(transaction.amount);
    }

    for (auto& [key, value] : storage) {
        CategoryStats temp;
        int s = value.size();
        double median = 0.0;
        sort(value.begin(), value.end());
        if (s % 2 == 1) {
            median = value[value.size() / 2];
        } else {
            median = (value[value.size() / 2] + value[(value.size() / 2) - 1]) / 2.0;
        }
        temp.median = median;

        vector<double> distances(value.size(), 0.0);
        for (size_t i = 0; i < value.size(); i++) {
            double distance = abs(value[i] - median);
            distances[i] = distance;
        }

        sort(distances.begin(), distances.end());
        double mad = 0.0;

        if (s % 2 == 1) {
            mad = distances[value.size() / 2];
        } else {
            mad = (distances[value.size() / 2] + distances[(value.size() / 2) - 1]) / 2.0;
        }
        temp.mad = mad;

        stats[key] = temp;
    }

    return stats;
}

}  // namespace

string detect_anomalies(const string& transactions_json) {
    json input = json::parse(transactions_json);
    vector<Transaction> transactions = input.get<vector<Transaction>>();

    auto stats = compute_category_stats(transactions);
    double threshold = 3.5;
    json anomalies = json::array();

    for (auto& transaction : transactions) {
        double amount = transaction.amount;
        double median = stats[transaction.category].median;
        double mad = stats[transaction.category].mad;
        if (mad == 0) { continue; }
        double z_score = 0.6745 * (amount - median) / mad;
        if (z_score > threshold) {
            json anomaly;
            anomaly["transactionId"] = transaction.id;
            anomaly["category"] = transaction.category;
            anomaly["merchant"] = transaction.merchant;
            anomaly["amount"] = transaction.amount;
            anomaly["date"] = transaction.date;
            anomaly["categoryMedian"] = median;
            anomaly["categoryMad"] = mad;

            anomalies.push_back(anomaly);
        }
    }

    json output;
    output["anomalies"] = anomalies;
    output["anomalyCount"] = anomalies.size();
    return output.dump();
}

// ============================================================================
// Subscription price-creep detection
// ============================================================================

namespace {

map<string, vector<Transaction>> group_by_merchant(const vector<Transaction>& transactions) {
    map<string, vector<Transaction>> grouped;

    for (const Transaction& transaction : transactions) {
        if (transaction.isRecurring) {
            grouped[transaction.merchant].push_back(transaction);
        }
    }

    return grouped;
}

}  // namespace

string detect_subscription_creep(const string& transactions_json) {
    json input = json::parse(transactions_json);
    vector<Transaction> transactions = input.get<vector<Transaction>>();

    auto grouped = group_by_merchant(transactions);

    json subscriptions = json::array();

    for (auto& [key, value] : grouped) {
        sort(value.begin(), value.end(), [](Transaction& a, Transaction& b) {
            return a.date < b.date;
        });
        if (value.front().amount < value.back().amount) {
            json subscription;
            subscription["merchant"] = key;
            subscription["category"] = value.front().category;
            subscription["firstAmount"] = value.front().amount;
            subscription["firstDate"] = value.front().date;
            subscription["latestAmount"] = value.back().amount;
            subscription["latestDate"] = value.back().date;

            subscriptions.push_back(subscription);
        }
    }

    json output;
    output["subscriptions"] = subscriptions;
    output["subscriptionCount"] = subscriptions.size();
    return output.dump();
}

// ============================================================================
// Category trend detection
// ============================================================================

namespace {

map<string, map<string, double>> group_by_category_and_month(const vector<Transaction>& transactions) {
    map<string, map<string, double>> grouped;

    for (const Transaction& transaction : transactions) {
        string month = transaction.date.substr(0, 7);
        grouped[transaction.category][month] += transaction.amount;
    }
    return grouped;
}

}  // namespace

string detect_category_trends(const string& transactions_json) {
    json input = json::parse(transactions_json);
    vector<Transaction> transactions = input.get<vector<Transaction>>();

    auto grouped = group_by_category_and_month(transactions);

    map<string, string> category_elasticity;
    for (const auto& t : transactions) {
        category_elasticity[t.category] = t.elasticity;
    }

    json trends = json::array();
    constexpr int MIN_CONSECUTIVE_RISING_MONTHS = 3;

    for (auto& [key, value] : grouped) {
        int count = 0;
        int curr = 0;
        double prev = 0;
        if (value.size() <= MIN_CONSECUTIVE_RISING_MONTHS) {
            continue;
        }

        for (auto& [inKey, inValue] : value) {
            if (count == 0) {
                prev = inValue;
                count++;
                continue;
            }
            if (prev < inValue) {
                curr++;
            } else {
                curr = 0;
            }
            if (curr >= MIN_CONSECUTIVE_RISING_MONTHS) {
                json trend;
                trend["category"] = key;
                if (category_elasticity[key] == "elastic") {
                    trend["actionability"] = "actionable";
                } else {
                    trend["actionability"] = "informational";
                }
                trends.push_back(trend);
                break;
            }
            prev = inValue;
            count++;
        }
    }

    json output;
    output["trends"] = trends;
    output["trendCount"] = trends.size();
    return output.dump();
}

// ============================================================================
// Combined entry point — this is what the Insights Lambda calls
// ============================================================================

string analyze(const string& transactions_json) {
    json anomaly_result = json::parse(detect_anomalies(transactions_json));
    json subscription_result = json::parse(detect_subscription_creep(transactions_json));
    json trend_result = json::parse(detect_category_trends(transactions_json));

    json output;
    output["anomalies"] = anomaly_result["anomalies"];
    output["anomalyCount"] = anomaly_result["anomalyCount"];
    output["subscriptions"] = subscription_result["subscriptions"];
    output["subscriptionCount"] = subscription_result["subscriptionCount"];
    output["trends"] = trend_result["trends"];
    output["trendCount"] = trend_result["trendCount"];

    return output.dump();
}

// ============================================================================
// pybind11 bindings — each detector individually callable (useful for
// testing/debugging), plus the combined analyze() the Lambda actually uses
// ============================================================================

PYBIND11_MODULE(insights_module, m) {
    m.doc() = "Financial dashboard C++ insights module";

    m.def(
        "detect_anomalies",
        &detect_anomalies,
        "Flags transactions whose amount is a robust statistical outlier "
        "(median + MAD) relative to their category"
    );

    m.def(
        "detect_subscription_creep",
        &detect_subscription_creep,
        "Flags recurring charges whose price has increased over time"
    );

    m.def(
        "detect_category_trends",
        &detect_category_trends,
        "Flags categories with 3+ consecutive months of rising spend, "
        "tagged actionable or informational based on elasticity"
    );

    m.def(
        "analyze",
        &analyze,
        "Runs all three detectors and returns one combined insights payload"
    );
}