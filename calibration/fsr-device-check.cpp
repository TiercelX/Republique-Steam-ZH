#include <windows.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

#include "api/include/dx12/ffx_api_dx12.h"
#include "upscalers/include/ffx_upscale.h"
#include "fsr-smoke-d3d12.h"

using Microsoft::WRL::ComPtr;

int Fail(const char* stage, unsigned long code)
{
    std::cerr << stage << " failed: 0x" << std::hex << code << '\n';
    return 1;
}

int main()
{
    ComPtr<IDXGIFactory1> factory;
    HRESULT result = CreateDXGIFactory1(IID_PPV_ARGS(&factory));
    if (FAILED(result)) return Fail("CreateDXGIFactory1", result);

    ComPtr<ID3D12Device> device;
    for (UINT index = 0; ; ++index)
    {
        ComPtr<IDXGIAdapter1> adapter;
        result = factory->EnumAdapters1(index, &adapter);
        if (FAILED(result)) return Fail("Find AMD D3D12 adapter", result);

        DXGI_ADAPTER_DESC1 description = {};
        if (FAILED(adapter->GetDesc1(&description)) || description.VendorId != 0x1002) continue;
        result = D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_12_0, IID_PPV_ARGS(&device));
        if (FAILED(result)) continue;
        std::wcout << L"Adapter: " << description.Description << L'\n';
        break;
    }

    HMODULE loader = LoadLibraryExW(L"amd_fidelityfx_loader_dx12.dll", nullptr,
        LOAD_LIBRARY_SEARCH_APPLICATION_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!loader) return Fail("Load AMD FSR loader next to this executable", GetLastError());
    const auto query = reinterpret_cast<PfnFfxQuery>(GetProcAddress(loader, "ffxQuery"));
    const auto create = reinterpret_cast<PfnFfxCreateContext>(GetProcAddress(loader, "ffxCreateContext"));
    const auto destroy = reinterpret_cast<PfnFfxDestroyContext>(GetProcAddress(loader, "ffxDestroyContext"));
    const auto dispatch = reinterpret_cast<PfnFfxDispatch>(GetProcAddress(loader, "ffxDispatch"));
    if (!query || !create || !destroy || !dispatch) return Fail("Resolve AMD FSR API", GetLastError());

    uint64_t count = 0;
    ffxQueryDescGetVersions versions = {};
    versions.header.type = FFX_API_QUERY_DESC_TYPE_GET_VERSIONS;
    versions.createDescType = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;
    versions.device = device.Get();
    versions.outputCount = &count;
    auto status = query(nullptr, &versions.header);
    if (status) return Fail("Query available providers", status);
    if (!count || count > 128) return Fail("Validate provider count", static_cast<unsigned long>(count));

    std::vector<const char*> names(static_cast<size_t>(count));
    std::vector<uint64_t> ids(static_cast<size_t>(count));
    versions.versionNames = names.data();
    versions.versionIds = ids.data();
    status = query(nullptr, &versions.header);
    if (status) return Fail("Read available providers", status);
    for (uint64_t i = 0; i < count; ++i)
        std::cout << "Provider: " << (names[i] ? names[i] : "(unnamed)") << '\n';

    ffxCreateBackendDX12Desc backend = {};
    backend.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12;
    backend.device = device.Get();
    ffxCreateContextDescUpscaleVersion version = {};
    version.header = { FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE_VERSION, &backend.header };
    version.version = FFX_UPSCALER_VERSION;
    ffxCreateContextDescUpscale effect = {};
    effect.header = { FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE, &version.header };
    effect.maxRenderSize = { 2560, 1440 };
    effect.maxUpscaleSize = { 2560, 1440 };
    ffxContext context = nullptr;
    status = create(&context, &effect.header, nullptr);
    if (status) return Fail("Create upscaling context", status);

    ffxQueryGetProviderVersion selected = {};
    selected.header.type = FFX_API_QUERY_DESC_TYPE_GET_PROVIDER_VERSION;
    status = query(&context, &selected.header);
    const bool knownProvider = !status && selected.versionName;
    bool dispatched = false;
    if (knownProvider)
    {
        std::cout << "Selected upscaler: " << selected.versionName << '\n';
        try
        {
            fsr_smoke::Dispatch(device.Get(), dispatch, &context, { 1706, 960 }, { 2560, 1440 });
            dispatched = true;
        }
        catch (const std::exception& error)
        {
            std::cerr << "GPU smoke check: " << error.what() << '\n';
        }
    }
    const auto destroyStatus = destroy(&context, nullptr);
    if (!knownProvider) return Fail("Read selected context provider", status);
    if (destroyStatus) return Fail("Destroy upscaling context", destroyStatus);
    return dispatched ? 0 : 1;
}
