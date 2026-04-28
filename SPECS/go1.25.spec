%global upstream_name    go

# Bootstrap Go (нужен уже установленный go для сборки go из исходников)
%global goroot_bootstrap /opt/golang

%global gopath           %{_datadir}/gocode

%ifarch aarch64
%global gohostarch       arm64
%else
%global gohostarch       amd64
%endif

# Куда ставим конкретную версию (параллельно)
%global go_root          /opt/%{upstream_name}-%{version}

# Общий "активный" путь (будет symlink от alternatives как SLAVE, не master)
%global go_root_link     /opt/%{upstream_name}

# Имя alternatives группы
%global alt_name         %{upstream_name}

# Приоритет alternatives: чем больше — тем “предпочтительнее”.
# 1.24.11 -> 12411
%global alt_priority     12509

%define debug_package %{nil}
%define __strip /bin/true

# RU: Отключаем автогенератор зависимостей (включая требования на libc.so), как в исходном spec.
# EN: Disable the automatic dependency generator (including libc.so requirements), as in the original spec.
%define _use_internal_dependency_generator 0
%define __find_requires %{nil}

Name:           go1.25
Version:        1.25.9
Release:        1%{?dist}
Summary:        Compiler and tools for the Go programming language
Summary(ru):    Компилятор и инструменты для языка программирования Go
License:        BSD-3-Clause
URL:            https://golang.org

Source0:        https://golang.org/dl/%{upstream_name}%{version}.src.tar.gz

Packager:       NICE SOFT GROUP LLC (ООО "НАЙС СОФТ ГРУПП") 5024245440 <niceos@ncsgp.ru>
Vendor:         NiceSOFT
Distribution:   NiceOS.Core
BugURL:         https://bugs.niceos.ru/
VCS:            https://git.niceos.ru/niceos/%{upstream_name}

# Runtime deps (минимально)
Requires:       gcc
Requires:       glibc

# alternatives нужны на этапе установки/удаления
Requires(post): chkconfig
Requires(postun): chkconfig

# Виртуальные provides, чтобы "Requires: go" мог удовлетворяться этой версией
Provides:       go = %{version}
Provides:       golang = %{version}
Provides:       golang(%{version}) = %{version}

%description
Go is an open source programming language originally developed at Google. It is designed for building efficient and
scalable applications, with strong support for concurrency and a rich standard library for networking and web
development. This package contains the Go compiler and core tooling.

%description -l ru
Go — язык программирования, разработанный в компании Google. Он предназначен для создания эффективных и
масштабируемых приложений, поддерживает параллельное выполнение задач и имеет богатую стандартную библиотеку для сети
и веб-разработки. Этот пакет содержит компилятор Go и основные инструменты.

%prep
# Tarball распаковывается в каталог "go"
%autosetup -p1 -n %{upstream_name}

%build
export GOHOSTOS=linux
export GOHOSTARCH=%{gohostarch}

# Bootstrap (в системе должен быть установлен рабочий go)
export GOROOT_BOOTSTRAP=%{goroot_bootstrap}

# Собираем из текущего дерева исходников
export GOROOT="`pwd`"
export GOPATH=%{gopath}

# ВАЖНО: встраиваем финальный GOROOT в /opt/go-<ver>
# (НЕ /opt/go)
export GOROOT_FINAL=%{go_root}

rm -f %{gopath}/src/runtime/*.c

pushd src
./make.bash --no-clean
popd

%install
rm -rf %{buildroot}
mkdir -p %{buildroot}%{go_root}

# Копируем полный runtime/toolchain tree в /opt/go-<ver>
cp -a api bin doc lib pkg src misc VERSION %{buildroot}%{go_root}

# RU: Удаляем ненужный zoneinfo (Go всегда сначала использует системный).
# EN: Remove the unnecessary zoneinfo (Go will always use the system one first).
rm -rfv %{buildroot}%{go_root}/lib/time

# RU: Удаляем Makefile документации.
# EN: Remove the doc Makefile.
rm -rfv %{buildroot}%{go_root}/doc/Makefile

# RU/EN: GOPATH каркас (shared, не завязан на версию) — просто чтобы каталоги были и принадлежали пакету
mkdir -p %{buildroot}%{gopath}/src/github.com/ \
         %{buildroot}%{gopath}/src/bitbucket.org/ \
         %{buildroot}%{gopath}/src/code.google.com/ \
         %{buildroot}%{gopath}/src/code.google.com/p/

%post
ALT_BIN="$(command -v alternatives 2>/dev/null || true)"

# /opt должен существовать, иначе slave-ссылка /opt/go не создастся корректно
mkdir -p /opt || :

if [ -n "$ALT_BIN" ] && [ -x "$ALT_BIN" ]; then
  # MASTER = /usr/bin/go
  # SLAVES:
  #   /usr/bin/gofmt -> .../bin/gofmt
  #   /opt/go        -> ... (корень toolchain)
  "$ALT_BIN" --install %{_bindir}/go %{alt_name} %{go_root}/bin/go %{alt_priority} \
    --slave %{_bindir}/gofmt gofmt %{go_root}/bin/gofmt \
    --slave %{go_root_link} go-root %{go_root} \
    >/dev/null 2>&1 || :
fi

# Fallback: если по какой-то причине alternatives не создал /opt/go — создаем сами
if [ ! -e "%{go_root_link}" ]; then
  ln -sfn "%{go_root}" "%{go_root_link}" >/dev/null 2>&1 || :
fi

%postun
if [ $1 -eq 0 ]; then
  ALT_BIN="$(command -v alternatives 2>/dev/null || true)"
  if [ -n "$ALT_BIN" ] && [ -x "$ALT_BIN" ]; then
    "$ALT_BIN" --remove %{alt_name} %{go_root}/bin/go >/dev/null 2>&1 || :
  fi
  # Если удалили последнюю версию и /opt/go остался битым — прибираем
  if [ -L "%{go_root_link}" ] && [ ! -e "%{go_root_link}" ]; then
    rm -f "%{go_root_link}" >/dev/null 2>&1 || :
  fi
fi

%files
%defattr(-,root,root)

# Go toolchain в /opt
%{go_root}/

# GOPATH каркас (shared)
%{gopath}/src

%changelog
* Tue Apr 28 2026 NiceOS Team <support@niceos.ru> - 1.25.9-1
- Install Go %{version} into /opt, manage go/gofmt and /opt/go via alternatives (no profile.d)
