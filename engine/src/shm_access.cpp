// Helper library for clients without atomic operations of their own, such as Python through ctypes
// (notes/framework/interfaces.md, Section 7): acquire loads, release stores, fetch-and-add and compare-and-swap on
// 64-bit and 32-bit words of shared memory. The words must be naturally aligned, as all counts of the layout are.
#include <atomic>
#include <cstdint>

static_assert(std::atomic<uint64_t>::is_always_lock_free, "64-bit atomics must be lock-free");
static_assert(std::atomic<uint32_t>::is_always_lock_free, "32-bit atomics must be lock-free");

#ifdef _WIN32
#define SCM_EXPORT extern "C" __declspec(dllexport)
#else
#define SCM_EXPORT extern "C" __attribute__((visibility("default")))
#endif

static std::atomic<uint64_t>* a64(void* p) { return reinterpret_cast<std::atomic<uint64_t>*>(p); }
static std::atomic<uint32_t>* a32(void* p) { return reinterpret_cast<std::atomic<uint32_t>*>(p); }

// 2: scm_cas_u64 added (race_audit.md, RACE-10)
SCM_EXPORT uint32_t scm_abi_version() { return 2; }

SCM_EXPORT uint64_t scm_load_u64(const void* p) {
    return a64(const_cast<void*>(p))->load(std::memory_order_acquire);
}

SCM_EXPORT void scm_store_u64(void* p, uint64_t v) { a64(p)->store(v, std::memory_order_release); }

SCM_EXPORT uint64_t scm_fetch_add_u64(void* p, uint64_t v) { return a64(p)->fetch_add(v, std::memory_order_acq_rel); }

SCM_EXPORT int scm_cas_u64(void* p, uint64_t expected, uint64_t desired) {
    return a64(p)->compare_exchange_strong(expected, desired, std::memory_order_acq_rel) ? 1 : 0;
}

SCM_EXPORT uint32_t scm_load_u32(const void* p) {
    return a32(const_cast<void*>(p))->load(std::memory_order_acquire);
}

SCM_EXPORT void scm_store_u32(void* p, uint32_t v) { a32(p)->store(v, std::memory_order_release); }

SCM_EXPORT int scm_cas_u32(void* p, uint32_t expected, uint32_t desired) {
    return a32(p)->compare_exchange_strong(expected, desired, std::memory_order_acq_rel) ? 1 : 0;
}

// A full fence, for a client that copies a record between two loads of its sequence count.
SCM_EXPORT void scm_fence() { std::atomic_thread_fence(std::memory_order_seq_cst); }
