Name:           p2pp
Version:        %{p2pp_version}
Release:        1%{?dist}
Summary:        Palette post-processing tool for PrusaSlicer
License:        GPL-3.0-only
URL:            https://github.com/vhspace/p2pp
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch
BuildRequires:  python3-devel
BuildRequires:  python3-setuptools
BuildRequires:  python3-rpm-macros
Requires:       python3-qt5
Requires:       python3-qt5-webengine
Requires:       python3-requests
Requires:       python3-requests-toolbelt
Requires:       python3-packaging

%description
Post-process PrusaSlicer G-code for multi-material printing with Mosaic Palette.

%prep
%autosetup

%build
%py3_build

%install
%py3_install

%files
%{_bindir}/p2pp
%{python3_sitelib}/p2pp/
%{python3_sitelib}/config/
%{python3_sitelib}/tower/
%{python3_sitelib}/version.py
%{python3_sitelib}/__pycache__/version.*
%{python3_sitelib}/p2pp-*.egg-info/
%{_datadir}/applications/p2pp.desktop
%{_datadir}/icons/hicolor/1024x1024/apps/p2pp.png
%{_datadir}/p2pp/
