// transaction.hpp — Transaction struct matching the DynamoDB schema,
// with automatic JSON conversion via nlohmann::json's ADL mechanism
// (to_json / from_json overloads let nlohmann::json convert Transaction
// objects directly, no manual field-by-field parsing needed elsewhere).

#pragma once
#include <string>
#include <nlohmann/json.hpp>
using std::string;

struct Transaction {
    long long id;
    string title;
    double amount;
    string date;          // ISO format: "YYYY-MM-DD"
    string merchant;
    string category;
    string elasticity;    // "elastic" or "inelastic"
    bool isAnomaly;
    bool isRecurring;
    string rawBatchS3Key; // optional, may be empty
};

// Struct -> JSON
inline void to_json(nlohmann::json& j, const Transaction& t) {
    j = nlohmann::json{
        {"id", t.id},
        {"title", t.title},
        {"amount", t.amount},
        {"date", t.date},
        {"merchant", t.merchant},
        {"category", t.category},
        {"elasticity", t.elasticity},
        {"isAnomaly", t.isAnomaly},
        {"isRecurring", t.isRecurring},
        {"rawBatchS3Key", t.rawBatchS3Key}
    };
}

// JSON -> struct
inline void from_json(const nlohmann::json& j, Transaction& t) {
    j.at("id").get_to(t.id);
    j.at("title").get_to(t.title);
    j.at("amount").get_to(t.amount);
    j.at("date").get_to(t.date);
    j.at("merchant").get_to(t.merchant);
    j.at("category").get_to(t.category);
    j.at("elasticity").get_to(t.elasticity);
    j.at("isAnomaly").get_to(t.isAnomaly);
    j.at("isRecurring").get_to(t.isRecurring);
    // rawBatchS3Key may be absent in hand-written test data — default to ""
    t.rawBatchS3Key = j.value("rawBatchS3Key", std::string(""));
}