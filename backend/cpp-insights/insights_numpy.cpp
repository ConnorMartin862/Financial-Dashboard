// insights_numpy.cpp — same median/MAD algorithm, but the Python<->C++
// boundary is crossed exactly once per call (as contiguous numpy buffers),
// not once per transaction. Category is passed as small integer codes
// (mapped from strings on the Python side, once) since raw pointer access
// to fixed-width numeric buffers is what makes this fast — strings would
// reintroduce per-row Python object overhead.

#include <pybind11/pybind11.h>
#include <pybind11/numpy.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <unordered_map>
#include <vector>

namespace py = pybind11;
using std::vector;

static double median_inplace(vector<double>& v) {
    std::sort(v.begin(), v.end());
    int s = v.size();
    if (s % 2 == 1) return v[s / 2];
    return (v[s / 2] + v[s / 2 - 1]) / 2.0;
}

// amounts: float64 array, shape (N,)
// category_codes: int32 array, shape (N,) — small integer per category
//
// Returns a dict of three arrays, each shape (N,), aligned by row index
// with the input: is_anomaly (bool), category_median (float64),
// category_mad (float64). Returning per-row stats (not just a bool mask)
// matters here because the JSON version's detect_anomalies() includes
// categoryMedian/categoryMad on every flagged anomaly — callers may rely
// on that, so this keeps output detail at parity rather than silently
// dropping it for speed.
py::dict detect_anomalies_numpy(
    py::array_t<double, py::array::c_style | py::array::forcecast> amounts,
    py::array_t<int32_t, py::array::c_style | py::array::forcecast> category_codes
) {
    auto amt = amounts.unchecked<1>();
    auto cat = category_codes.unchecked<1>();
    ssize_t n = amt.shape(0);

    // Group amounts by category code (single pass, no Python objects touched)
    std::unordered_map<int32_t, vector<double>> by_category;
    for (ssize_t i = 0; i < n; i++) {
        by_category[cat(i)].push_back(amt(i));
    }

    std::unordered_map<int32_t, std::pair<double, double>> stats;  // code -> (median, mad)
    for (auto& [code, values] : by_category) {
        vector<double> v = values;  // copy since median_inplace sorts
        double med = median_inplace(v);
        vector<double> distances(v.size());
        for (size_t i = 0; i < v.size(); i++) distances[i] = std::abs(v[i] - med);
        double mad = median_inplace(distances);
        stats[code] = {med, mad};
    }

    py::array_t<bool> is_anomaly(n);
    py::array_t<double> category_median(n);
    py::array_t<double> category_mad(n);
    auto anomaly_res = is_anomaly.mutable_unchecked<1>();
    auto median_res = category_median.mutable_unchecked<1>();
    auto mad_res = category_mad.mutable_unchecked<1>();
    double threshold = 3.5;

    for (ssize_t i = 0; i < n; i++) {
        auto [median, mad] = stats[cat(i)];
        median_res(i) = median;
        mad_res(i) = mad;
        if (mad == 0) { anomaly_res(i) = false; continue; }
        double z = 0.6745 * (amt(i) - median) / mad;
        anomaly_res(i) = z > threshold;
    }

    py::dict result;
    result["is_anomaly"] = is_anomaly;
    result["category_median"] = category_median;
    result["category_mad"] = category_mad;
    return result;
}

PYBIND11_MODULE(insights_numpy_module, m) {
    m.doc() = "Buffer-based (numpy) version — one boundary crossing per call, not per row";
    m.def("detect_anomalies", &detect_anomalies_numpy);
}