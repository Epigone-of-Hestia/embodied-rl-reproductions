#include <ATen/record_function.h>
#include <pybind11/pybind11.h>
#include <memory>
#include <string>

// FUNCTION uses Kineto's default correlation flow; USER_SCOPE uses another flow.
// A marker only: no tensor operation, kernel change or device synchronization.
class BudgetRange {
 public:
  explicit BudgetRange(std::string name)
      : name_(std::move(name)), guard_(std::make_unique<at::RecordFunction>(at::RecordScope::FUNCTION)) {
    if (guard_->isActive()) guard_->before(name_);
  }
  void close() { guard_.reset(); }
 private:
  std::string name_;
  std::unique_ptr<at::RecordFunction> guard_;
};

PYBIND11_MODULE(TORCH_EXTENSION_NAME, m) {
  pybind11::class_<BudgetRange>(m, "BudgetRange")
      .def(pybind11::init<std::string>())
      .def("close", &BudgetRange::close);
}
