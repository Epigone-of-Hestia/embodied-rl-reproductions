#include <pybind11/pybind11.h>
#include <cupti.h>
#include <cupti_activity.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <atomic>
#include <cstdlib>
#include <map>
#include <mutex>
#include <stdexcept>
#include <string>
#include <vector>

namespace py = pybind11;
struct Event {
  std::string category, name;
  uint64_t start, end, pid, tid;
  std::map<std::string, uint64_t> args;
};
struct Link { uint32_t correlation, kind; uint64_t external; };
static std::mutex lock;
static std::vector<Event> events;
static std::vector<Link> links;
static std::vector<std::string> errors;
static uint64_t dropped = 0, invalid = 0, origin = 0;
static std::atomic<uint64_t> next_id{1};
static bool active = false, registered = false;
static const CUpti_ActivityKind kinds[] = {
  CUPTI_ACTIVITY_KIND_DRIVER, CUPTI_ACTIVITY_KIND_RUNTIME,
  CUPTI_ACTIVITY_KIND_EXTERNAL_CORRELATION, CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL,
  CUPTI_ACTIVITY_KIND_MEMCPY, CUPTI_ACTIVITY_KIND_MEMSET
};

static void check(CUptiResult result) {
  if (result != CUPTI_SUCCESS) {
    const char* message = nullptr;
    cuptiGetResultString(result, &message);
    throw std::runtime_error(message ? message : "CUPTI error");
  }
}
static uint64_t timestamp() { uint64_t result; check(cuptiGetTimestamp(&result)); return result; }
static void append(Event event) {
  std::lock_guard<std::mutex> guard(lock);
  if (!event.start || event.end < event.start) { ++invalid; return; }
  events.push_back(std::move(event));
}
static void CUPTIAPI requested(uint8_t** buffer, size_t* size, size_t* maximum) {
  *size = 1024 * 1024; *maximum = 0;
  *buffer = static_cast<uint8_t*>(std::malloc(*size));
  if (!*buffer) std::abort();
}
static void CUPTIAPI completed(CUcontext context, uint32_t stream, uint8_t* buffer,
                               size_t size, size_t valid_size) {
  CUpti_Activity* record = nullptr;
  try {
    while (valid_size) {
      CUptiResult status = cuptiActivityGetNextRecord(buffer, valid_size, &record);
      if (status == CUPTI_ERROR_MAX_LIMIT_REACHED) break;
      check(status);
      if (record->kind == CUPTI_ACTIVITY_KIND_EXTERNAL_CORRELATION) {
        auto* r = reinterpret_cast<CUpti_ActivityExternalCorrelation*>(record);
        std::lock_guard<std::mutex> guard(lock);
        links.push_back({r->correlationId, static_cast<uint32_t>(r->externalKind), r->externalId});
      } else if (record->kind == CUPTI_ACTIVITY_KIND_DRIVER || record->kind == CUPTI_ACTIVITY_KIND_RUNTIME) {
        auto* r = reinterpret_cast<CUpti_ActivityAPI*>(record);
        bool driver = record->kind == CUPTI_ACTIVITY_KIND_DRIVER;
        const char* name = nullptr;
        check(cuptiGetCallbackName(driver ? CUPTI_CB_DOMAIN_DRIVER_API : CUPTI_CB_DOMAIN_RUNTIME_API, r->cbid, &name));
        append({driver ? "cuda_driver" : "cuda_runtime", name ? name : "unknown_api", r->start, r->end,
                r->processId, r->threadId, {{"correlation", uint64_t(r->correlationId)}, {"cbid", uint64_t(r->cbid)}, {"return_value", uint64_t(r->returnValue)}}});
      } else if (record->kind == CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL) {
        auto* r = reinterpret_cast<CUpti_ActivityKernel8*>(record);
        append({"kernel", r->name, r->start, r->end, 0, r->streamId,
                {{"correlation", uint64_t(r->correlationId)}, {"device", uint64_t(r->deviceId)}, {"context", uint64_t(r->contextId)}, {"stream", uint64_t(r->streamId)}}});
      } else if (record->kind == CUPTI_ACTIVITY_KIND_MEMCPY) {
        auto* r = reinterpret_cast<CUpti_ActivityMemcpy5*>(record);
        append({"gpu_memcpy", "memcpy_kind_" + std::to_string(r->copyKind), r->start, r->end, 0, r->streamId,
                {{"correlation", uint64_t(r->correlationId)}, {"bytes", uint64_t(r->bytes)}, {"device", uint64_t(r->deviceId)}, {"context", uint64_t(r->contextId)}, {"stream", uint64_t(r->streamId)}}});
      } else if (record->kind == CUPTI_ACTIVITY_KIND_MEMSET) {
        auto* r = reinterpret_cast<CUpti_ActivityMemset4*>(record);
        append({"gpu_memset", "memset", r->start, r->end, 0, r->streamId,
                {{"correlation", uint64_t(r->correlationId)}, {"bytes", uint64_t(r->bytes)}, {"device", uint64_t(r->deviceId)}, {"context", uint64_t(r->contextId)}, {"stream", uint64_t(r->streamId)}}});
      }
    }
    size_t count = 0;
    check(cuptiActivityGetNumDroppedRecords(context, stream, &count));
    std::lock_guard<std::mutex> guard(lock); dropped += count;
  } catch (const std::exception& error) {
    std::lock_guard<std::mutex> guard(lock); errors.push_back(error.what());
  }
  std::free(buffer);
}

class Range {
  std::string name_;
  uint64_t id_, start_, tid_;
  bool closed_ = false;
 public:
  explicit Range(std::string name) : name_(std::move(name)), id_(next_id++),
      start_(timestamp()), tid_(syscall(SYS_gettid)) {
    if (!active) throw std::runtime_error("Range outside CUPTI session");
    check(cuptiActivityPushExternalCorrelationId(CUPTI_EXTERNAL_CORRELATION_KIND_CUSTOM2, id_));
  }
  void close() {
    if (closed_) return;
    uint64_t popped = 0;
    check(cuptiActivityPopExternalCorrelationId(CUPTI_EXTERNAL_CORRELATION_KIND_CUSTOM2, &popped));
    if (popped != id_) throw std::runtime_error("Unbalanced CUPTI range stack");
    append({"user_annotation", name_, start_, timestamp(), static_cast<uint64_t>(getpid()), tid_, {{"External id", id_}}});
    closed_ = true;
  }
};

static void start() {
  if (active) throw std::runtime_error("Nested CUPTI sessions are not supported");
  if (!registered) { check(cuptiActivityRegisterCallbacks(requested, completed)); registered = true; }
  events.clear(); links.clear(); errors.clear(); dropped = invalid = 0;
  origin = timestamp();
  for (auto kind : kinds) check(cuptiActivityEnable(kind));
  active = true;
}
static py::dict stop() {
  if (!active) throw std::runtime_error("No CUPTI session");
  // Caller drains Warp and Torch before stopping. Do not manufacture completion
  // or insert per-stage synchronization into the async measurement path.
  for (auto kind : kinds) check(cuptiActivityDisable(kind));
  check(cuptiActivityFlushAll(0));
  active = false;
  std::lock_guard<std::mutex> guard(lock);
  py::list rows, correlations, error_rows;
  for (const auto& e : events) {
    py::dict args;
    for (const auto& item : e.args) args[py::str(item.first)] = item.second;
    py::dict row;
    row["ph"] = "X"; row["cat"] = e.category; row["name"] = e.name;
    row["pid"] = e.pid; row["tid"] = e.tid;
    row["ts"] = (static_cast<double>(e.start) - origin) / 1000.0;
    row["dur"] = (e.end - e.start) / 1000.0; row["args"] = args;
    rows.append(row);
  }
  for (const auto& link : links) {
    py::dict row;
    row["correlation_id"] = link.correlation; row["external_id"] = link.external;
    row["external_kind"] = link.kind; correlations.append(row);
  }
  for (const auto& error : errors) error_rows.append(error);
  uint32_t version = 0; check(cuptiGetVersion(&version));
  py::dict metadata;
  metadata["backend"] = "CUPTI activity API, no Kineto";
  metadata["cupti_version"] = version; metadata["external_kind"] = 5;
  metadata["dropped_records"] = dropped; metadata["invalid_timestamps"] = invalid;
  metadata["errors"] = error_rows;
  py::dict result;
  result["traceEvents"] = rows; result["budget_external_correlations"] = correlations;
  result["collector"] = metadata;
  return result;
}
PYBIND11_MODULE(TORCH_EXTENSION_NAME, module) {
  module.def("start", &start); module.def("stop", &stop);
  py::class_<Range>(module, "Range").def(py::init<std::string>()).def("close", &Range::close);
}
